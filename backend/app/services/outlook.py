import base64
import hashlib
import secrets
import urllib.parse
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ..models.outlook import OutlookToken
from ..models.user import User
from ..schemas.outlook import OutlookStatus
from ..services.settings import get_setting
from .password_vault import decrypt_secret, encrypt_secret

SCOPES = "openid profile email offline_access User.Read Calendars.ReadWrite Mail.Send"
GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def get_config(db: Session) -> dict:
    return {
        "tenant_id": get_setting(db, "outlook.tenant_id", ""),
        "client_id": get_setting(db, "outlook.client_id", ""),
        "redirect_uri": get_setting(db, "outlook.redirect_uri", "http://localhost:8000/api/outlook/callback"),
        "enabled": get_setting(db, "outlook.enabled", "false").lower() in ("true", "1", "yes"),
        "client_secret_set": bool(get_setting(db, "outlook.client_secret", "")),
    }


def is_configured(db: Session) -> bool:
    config = get_config(db)
    return bool(config["enabled"] and config["tenant_id"] and config["client_id"])


def _token_url(db: Session) -> str:
    tenant = get_setting(db, "outlook.tenant_id", "")
    return f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"


def build_auth_url(db: Session, state: str, verifier: str) -> str:
    config = get_config(db)
    if not config["client_id"] or not config["tenant_id"] or not config["redirect_uri"]:
        raise HTTPException(status_code=400, detail="Outlook integration is not fully configured")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    query = urllib.parse.urlencode(
        {
            "client_id": config["client_id"],
            "response_type": "code",
            "redirect_uri": config["redirect_uri"],
            "response_mode": "query",
            "scope": SCOPES,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
    )
    tenant = config["tenant_id"]
    return f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize?{query}"


def exchange_code(db: Session, user: User, state_row, code: str) -> OutlookToken:
    config = get_config(db)
    secret = get_setting(db, "outlook.client_secret", "")
    response = httpx.post(
        _token_url(db),
        data={
            "client_id": config["client_id"],
            "client_secret": secret,
            "code": code,
            "redirect_uri": state_row.redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": state_row.code_verifier,
            "scope": SCOPES,
        },
        timeout=30,
    )
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Microsoft sign-in failed: {response.text[:300]}")
    tokens = response.json()
    access_token = tokens.get("access_token")
    refresh_token = tokens.get("refresh_token")
    if not access_token or not refresh_token:
        raise HTTPException(status_code=502, detail="Microsoft did not return a usable token set")
    profile = graph_request("GET", "/me", access_token)
    existing = db.query(OutlookToken).filter(OutlookToken.user_id == user.id).first()
    if existing:
        record = existing
    else:
        record = OutlookToken(user_id=user.id)
        db.add(record)
    record.email = profile.get("mail") or profile.get("userPrincipalName")
    record.display_name = profile.get("displayName")
    record.access_token_encrypted = encrypt_secret(access_token)
    record.refresh_token_encrypted = encrypt_secret(refresh_token)
    record.scopes = tokens.get("scope") or SCOPES
    record.expires_at = _now() + timedelta(seconds=int(tokens.get("expires_in", 3600)))
    record.connected_at = _now()
    db.commit()
    db.refresh(record)
    return record


def status(db: Session, user: User) -> OutlookStatus:
    record = db.query(OutlookToken).filter(OutlookToken.user_id == user.id).first()
    return OutlookStatus(
        connected=record is not None,
        email=record.email if record else None,
        display_name=record.display_name if record else None,
        expires_at=record.expires_at if record else None,
        scopes=record.scopes if record else None,
        configured=is_configured(db),
    )


def _refresh(db: Session, record: OutlookToken) -> tuple[str, str]:
    config = get_config(db)
    secret = get_setting(db, "outlook.client_secret", "")
    response = httpx.post(
        _token_url(db),
        data={
            "client_id": config["client_id"],
            "client_secret": secret,
            "refresh_token": decrypt_secret(record.refresh_token_encrypted),
            "grant_type": "refresh_token",
            "scope": SCOPES,
        },
        timeout=30,
    )
    if response.status_code >= 400:
        raise HTTPException(status_code=401, detail="Outlook session expired. Please reconnect.")
    tokens = response.json()
    access = tokens.get("access_token")
    if not access:
        raise HTTPException(status_code=502, detail="Microsoft did not return an access token")
    refresh = tokens.get("refresh_token") or decrypt_secret(record.refresh_token_encrypted)
    record.access_token_encrypted = encrypt_secret(access)
    record.refresh_token_encrypted = encrypt_secret(refresh)
    record.expires_at = _now() + timedelta(seconds=int(tokens.get("expires_in", 3600)))
    db.commit()
    return access, refresh


def get_access_token(db: Session, user: User) -> str:
    record = db.query(OutlookToken).filter(OutlookToken.user_id == user.id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Outlook is not connected for this user")
    if record.expires_at and record.expires_at > _now() + timedelta(seconds=60):
        return decrypt_secret(record.access_token_encrypted)
    access, _ = _refresh(db, record)
    return access


def graph_request(
    method: str,
    path: str,
    token: str,
    body: dict | None = None,
    params: dict | None = None,
) -> dict | None:
    response = httpx.request(
        method,
        f"{GRAPH_BASE}{path}",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=body,
        params=params,
        timeout=30,
    )
    if response.status_code >= 400:
        try:
            detail = response.json().get("error", {}).get("message", response.text[:300])
        except ValueError:
            detail = response.text[:300]
        raise HTTPException(status_code=502, detail=f"Microsoft Graph error: {detail}")
    if response.status_code == 204 or not response.content:
        return None
    return response.json()


def create_event(
    db: Session,
    user: User,
    subject: str,
    html_body: str,
    start_at: datetime,
    end_at: datetime,
    attendees: list[str],
    teams_meeting: bool,
    reminder_minutes: int = 15,
) -> dict:
    token = get_access_token(db, user)
    payload: dict = {
        "subject": subject,
        "body": {"contentType": "HTML", "content": html_body},
        "start": {"dateTime": _iso(start_at), "timeZone": "UTC"},
        "end": {"dateTime": _iso(end_at), "timeZone": "UTC"},
        "attendees": [
            {"emailAddress": {"address": email, "name": email}, "type": "required"}
            for email in attendees
        ],
        "isReminderOn": True,
        "reminderMinutesBeforeStart": reminder_minutes,
        "responseRequested": True,
    }
    if teams_meeting:
        payload["isOnlineMeeting"] = True
        payload["onlineMeetingProvider"] = "teamsForBusiness"
    event = graph_request("POST", "/me/events", token, payload) or {}
    join_url = (
        (event.get("onlineMeeting") or {}).get("joinUrl")
        or event.get("onlineMeetingUrl")
        or event.get("joinUrl")
    )
    return {
        "id": event.get("id"),
        "web_link": event.get("webLink"),
        "join_url": join_url,
    }


def delete_event(db: Session, user: User, event_id: str) -> None:
    token = get_access_token(db, user)
    graph_request("DELETE", f"/me/events/{urllib.parse.quote(event_id)}", token)


def send_mail(db: Session, user: User, recipient: str, subject: str, html_body: str) -> None:
    token = get_access_token(db, user)
    graph_request(
        "POST",
        "/me/sendMail",
        token,
        {
            "message": {
                "subject": subject,
                "body": {"contentType": "HTML", "content": html_body},
                "toRecipients": [{"emailAddress": {"address": recipient}}],
            },
            "saveToSentItems": True,
        },
    )


def get_free_busy(
    db: Session,
    user: User,
    emails: list[str],
    start_at: datetime,
    end_at: datetime,
) -> list[str]:
    token = get_access_token(db, user)
    result = graph_request(
        "POST",
        "/me/getSchedule",
        token,
        {
            "schedules": emails,
            "startTime": {"dateTime": _iso(start_at), "timeZone": "UTC"},
            "endTime": {"dateTime": _iso(end_at), "timeZone": "UTC"},
            "availabilityViewInterval": 15,
        },
    ) or {}
    busy: list[str] = []
    for item in result.get("value", []):
        status_value = (item.get("status") or "free").lower()
        if status_value not in ("free", "unknown"):
            busy.append(status_value)
    return busy
