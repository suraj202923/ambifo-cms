from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..errors import AssistOneError
from ..logging import get_logger, log_event
from ..models import (
    AuditEvent,
    Meeting,
    MeetingParticipant,
    MicrosoftConnection,
    OAuthState,
    UsersRef,
)
from ..security.service_auth import ServicePrincipal
from ..security.tokens import decrypt_secret, encrypt_secret
from .graph_calendar import CalendarEvent, list_calendar_events
from .graph_transcripts import resolve_online_meeting
from .microsoft_oauth import (
    AuthorizationRequest,
    build_authorize_url,
    exchange_code,
    get_me,
    refresh_access_token,
    revoke_best_effort,
    state_is_valid,
)

logger = get_logger("assistone.connections")

UPDATABLE_STATUSES = {"DISCOVERED", "NOT_ELIGIBLE", "IGNORED"}
CANCELLABLE_STATUSES = {"DISCOVERED", "ELIGIBILITY_CHECK", "AWAITING_TRANSCRIPT", "CAPTURE_FAILED"}


def _audit(
    db: Session,
    user_ref_id: Any,
    entity_type: str,
    entity_id: Any,
    action: str,
    metadata: dict[str, Any],
) -> None:
    db.add(
        AuditEvent(
            actor_user_ref_id=user_ref_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            metadata_json=metadata,
        )
    )


def _get_or_create_user_ref(db: Session, principal: ServicePrincipal) -> UsersRef:
    user = db.execute(select(UsersRef).where(UsersRef.crm_user_id == principal.crm_user_id)).scalar_one_or_none()
    if user is None:
        user = UsersRef(
            crm_user_id=principal.crm_user_id,
            email=principal.email,
            is_admin=principal.is_admin,
        )
        db.add(user)
        db.flush()
    else:
        user.email = principal.email
        user.is_admin = principal.is_admin
    return user


def _find_connection(db: Session, user_ref_id: Any) -> MicrosoftConnection | None:
    return db.execute(
        select(MicrosoftConnection).where(MicrosoftConnection.user_ref_id == user_ref_id)
    ).scalar_one_or_none()


def create_authorization_state(
    db: Session,
    settings: Settings,
    principal: ServicePrincipal,
) -> AuthorizationRequest:
    request = build_authorize_url(settings)
    user = _get_or_create_user_ref(db, principal)
    db.add(
        OAuthState(
            state=request.state,
            user_ref_id=user.id,
            code_verifier=request.code_verifier,
            redirect_uri=request.redirect_uri,
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.oauth_state_ttl_seconds),
        )
    )
    _audit(db, user.id, "user_ref", user.id, "oauth_authorize_started", {"scopes_count": len(settings.oauth_scopes)})
    db.commit()
    return request


async def complete_oauth_callback(
    db: Session,
    settings: Settings,
    code: str,
    state: str,
    client: httpx.AsyncClient,
) -> str:
    oauth_state = db.execute(select(OAuthState).where(OAuthState.state == state)).scalar_one_or_none()
    if oauth_state is None:
        raise AssistOneError("INVALID_STATE", "OAuth state is unknown or already used", 400)
    expires_at = oauth_state.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if not state_is_valid(expires_at.timestamp()):
        db.delete(oauth_state)
        db.commit()
        raise AssistOneError("INVALID_STATE", "OAuth state expired", 400)

    user_ref_id = oauth_state.user_ref_id
    code_verifier = oauth_state.code_verifier
    redirect_uri = oauth_state.redirect_uri
    db.delete(oauth_state)
    db.commit()

    tokens = await exchange_code(settings, code, code_verifier, redirect_uri, client)
    me = await get_me(settings, tokens.access_token, client)
    aad_user_id = me.get("id") if isinstance(me.get("id"), str) else None
    email = me.get("mail") or me.get("userPrincipalName")
    if not isinstance(email, str) or not email:
        raise AssistOneError("UPSTREAM_ERROR", "Microsoft account email unavailable", 502)

    connection = _find_connection(db, user_ref_id)
    if connection is None:
        connection = MicrosoftConnection(user_ref_id=user_ref_id, email=email.lower())
        db.add(connection)
    connection.aad_user_id = aad_user_id
    connection.email = email.lower()
    connection.access_token_enc = encrypt_secret(tokens.access_token, settings)
    connection.refresh_token_enc = encrypt_secret(tokens.refresh_token or "", settings)
    connection.scopes = tokens.scope
    connection.expires_at = datetime.fromtimestamp(tokens.expires_at, tz=timezone.utc)
    connection.status = "active"
    connection.disconnected_at = None
    db.flush()
    _audit(db, user_ref_id, "microsoft_connection", connection.id, "oauth_connected", {"scopes": tokens.scope})
    db.commit()
    return f"{settings.ui_redirect_url.rstrip('/')}?connected=1"


def get_connection_status(
    db: Session,
    settings: Settings,
    principal: ServicePrincipal,
) -> dict[str, Any]:
    user = db.execute(select(UsersRef).where(UsersRef.crm_user_id == principal.crm_user_id)).scalar_one_or_none()
    connection = _find_connection(db, user.id) if user is not None else None
    granted = set(connection.scopes.split()) if connection and connection.scopes else set()
    return {
        "connected": connection is not None and connection.status == "active",
        "status": connection.status if connection else "not_connected",
        "email": connection.email if connection else None,
        "tenant_id": connection.tenant_id if connection else None,
        "scopes": sorted(granted),
        "requested_scopes": list(settings.oauth_scopes),
        "missing_scopes": sorted(set(settings.oauth_scopes) - granted),
        "expires_at": connection.expires_at.isoformat() if connection else None,
        "tenant_policy_preflight": "Not tested",
    }


def cancel_pending_capture(
    db: Session,
    user_ref_id: Any,
    blocked_code: str,
    target_status: str = "IGNORED",
) -> int:
    pending = db.execute(
        select(Meeting).where(
            Meeting.user_ref_id == user_ref_id,
            Meeting.status.in_(CANCELLABLE_STATUSES),
        )
    ).scalars().all()
    for meeting in pending:
        meeting.status = target_status
        meeting.blocked_code = blocked_code
        meeting.next_poll_at = None
    return len(pending)


def disconnect(db: Session, principal: ServicePrincipal) -> None:
    user = db.execute(select(UsersRef).where(UsersRef.crm_user_id == principal.crm_user_id)).scalar_one_or_none()
    connection = _find_connection(db, user.id) if user is not None else None
    revoke_best_effort()
    if connection is not None:
        connection.access_token_enc = ""
        connection.refresh_token_enc = ""
        connection.status = "revoked"
        connection.disconnected_at = datetime.now(timezone.utc)
        cancel_pending_capture(db, user.id, "DISCONNECTED", target_status="IGNORED")
        _audit(db, user.id, "microsoft_connection", connection.id, "oauth_disconnected", {})
        db.commit()


async def get_valid_access_token(
    db: Session,
    settings: Settings,
    connection: MicrosoftConnection,
    client: httpx.AsyncClient,
) -> str:
    if connection.status != "active":
        raise AssistOneError("CONSENT_ERROR", "Microsoft connection is not active", 401)
    expires_at = connection.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at > datetime.now(timezone.utc) + timedelta(seconds=60):
        return decrypt_secret(connection.access_token_enc, settings)
    try:
        tokens = await refresh_access_token(settings, decrypt_secret(connection.refresh_token_enc, settings), client)
    except AssistOneError as exc:
        if exc.code == "CONSENT_ERROR":
            connection.status = "consent_error"
            _audit(db, connection.user_ref_id, "microsoft_connection", connection.id, "consent_error", {})
            db.commit()
        raise
    connection.access_token_enc = encrypt_secret(tokens.access_token, settings)
    if tokens.refresh_token:
        connection.refresh_token_enc = encrypt_secret(tokens.refresh_token, settings)
    connection.scopes = tokens.scope
    connection.expires_at = datetime.fromtimestamp(tokens.expires_at, tz=timezone.utc)
    _audit(db, connection.user_ref_id, "microsoft_connection", connection.id, "token_refreshed", {})
    db.commit()
    return tokens.access_token


async def sync_calendar(
    db: Session,
    settings: Settings,
    principal: ServicePrincipal,
    client: httpx.AsyncClient,
    now: datetime | None = None,
) -> dict[str, int]:
    user = db.execute(select(UsersRef).where(UsersRef.crm_user_id == principal.crm_user_id)).scalar_one_or_none()
    connection = _find_connection(db, user.id) if user is not None else None
    if connection is None or connection.status != "active":
        raise AssistOneError("CONSENT_ERROR", "Connect a Microsoft account before syncing calendar", 401)
    access_token = await get_valid_access_token(db, settings, connection, client)
    events = await list_calendar_events(settings, access_token, client, now=now)

    created = 0
    updated = 0
    ignored = 0
    for event in events:
        online_meeting_id: str | None = None
        if event.is_teams_meeting and event.join_web_url and not event.is_cancelled:
            try:
                online_meeting_id = await resolve_online_meeting(
                    settings, event.join_web_url, access_token, client
                )
            except AssistOneError as exc:
                if exc.code == "CONSENT_ERROR":
                    raise
                log_event(
                    logger,
                    30,
                    "online_meeting_resolution_failed",
                    calendar_event_id=event.calendar_event_id[:64],
                    code=exc.code,
                )
        outcome = _upsert_meeting(db, user.id, event, online_meeting_id)
        if outcome == "created":
            created += 1
        elif outcome == "updated":
            updated += 1
        else:
            ignored += 1
    _audit(
        db,
        user.id,
        "microsoft_connection",
        connection.id,
        "calendar_synced",
        {"created": created, "updated": updated, "ignored": ignored},
    )
    db.commit()
    return {"created": created, "updated": updated, "ignored": ignored, "total": len(events)}


def _upsert_meeting(
    db: Session,
    user_ref_id: Any,
    event: CalendarEvent,
    online_meeting_id: str | None = None,
) -> str:
    existing = db.execute(
        select(Meeting).where(
            Meeting.user_ref_id == user_ref_id,
            Meeting.calendar_event_id == event.calendar_event_id,
        )
    ).scalar_one_or_none()
    if event.is_cancelled:
        status = "IGNORED"
        blocked_code = "CANCELLED"
    elif event.is_live_event:
        status = "NOT_ELIGIBLE"
        blocked_code = "LIVE_EVENT"
    elif not event.is_teams_meeting:
        status = "NOT_ELIGIBLE"
        blocked_code = "NO_TEAMS_URL"
    elif online_meeting_id is None:
        status = "NOT_ELIGIBLE"
        blocked_code = "ONLINE_MEETING_NOT_FOUND"
    else:
        status = "DISCOVERED"
        blocked_code = None

    if existing is None:
        meeting = Meeting(
            user_ref_id=user_ref_id,
            calendar_event_id=event.calendar_event_id,
            event_series_id=event.event_series_id,
            online_meeting_id=online_meeting_id,
            join_web_url_hash=event.join_web_url_hash,
            subject=event.subject,
            start_at=event.start_at,
            end_at=event.end_at,
            organizer_email=event.organizer_email,
            status=status,
            blocked_code=blocked_code,
        )
        db.add(meeting)
        db.flush()
        if event.organizer_email:
            db.add(
                MeetingParticipant(
                    meeting_id=meeting.id,
                    email=event.organizer_email,
                    role="organizer",
                )
            )
        for email in event.attendee_emails:
            if email != event.organizer_email:
                db.add(MeetingParticipant(meeting_id=meeting.id, email=email, role="unknown"))
        return "created"

    existing.event_series_id = event.event_series_id
    if online_meeting_id:
        existing.online_meeting_id = online_meeting_id
    existing.join_web_url_hash = event.join_web_url_hash
    existing.subject = event.subject
    existing.start_at = event.start_at
    existing.end_at = event.end_at
    existing.organizer_email = event.organizer_email
    if existing.status in UPDATABLE_STATUSES or event.is_cancelled:
        existing.status = status
        existing.blocked_code = blocked_code
    return "updated" if not event.is_cancelled else "ignored"
