import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import ActionItem, CrmMeetingLink, CrmSyncQueue, SummaryVersion, UsersRef
from ..security.service_auth import b64url_encode
from .connections import _audit

CRM_AUDIENCE = "ambifo-crm"
CRM_ISSUER = "assistone"
TOKEN_TTL_SECONDS = 300


def sign_assistone_service_jwt(claims: dict[str, Any], key: str, ttl_seconds: int = TOKEN_TTL_SECONDS) -> str:
    now = int(time.time())
    payload = {"aud": CRM_AUDIENCE, "iss": CRM_ISSUER, "iat": now, "exp": now + ttl_seconds, **claims}
    header_segment = b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload_segment = b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_segment}.{payload_segment}".encode("ascii")
    signature = hmac.new(key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_segment}.{payload_segment}.{b64url_encode(signature)}"


def resolve_crm_customer_id(db: Session, meeting_id: UUID) -> int | None:
    row = db.execute(
        select(CrmMeetingLink)
        .where(CrmMeetingLink.meeting_id == meeting_id)
        .order_by(CrmMeetingLink.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    return row.crm_customer_id if row else None


def build_sync_payload(
    db: Session,
    meeting: Any,
    summary: SummaryVersion,
    items: list[ActionItem],
    crm_customer_id: int,
    actor: UsersRef | None,
) -> dict[str, Any]:
    return {
        "source_meeting_id": str(meeting.id),
        "summary_version_id": str(summary.id),
        "crm_customer_id": crm_customer_id,
        "approved_by": actor.crm_user_id if actor else None,
        "summary_text": summary.summary_text,
        "action_items": [
            {
                "idempotency_key": f"action_item:{item.id}",
                "title": item.title,
                "description": item.details,
                "owner_email": item.owner_email,
                "due_at": (item.due_at.replace(tzinfo=timezone.utc) if item.due_at and item.due_at.tzinfo is None else item.due_at).isoformat()
                if item.due_at
                else None,
            }
            for item in items
        ],
    }


def enqueue_crm_sync(
    db: Session,
    meeting: Any,
    summary: SummaryVersion,
    approved_items: list[ActionItem],
    actor_user_ref_id: UUID | None,
) -> list[CrmSyncQueue]:
    crm_customer_id = resolve_crm_customer_id(db, meeting.id)
    if crm_customer_id is None or not approved_items:
        return []

    queued: list[CrmSyncQueue] = []
    for item in approved_items:
        key = f"action_item:{item.id}"
        existing = db.execute(select(CrmSyncQueue).where(CrmSyncQueue.idempotency_key == key)).scalar_one_or_none()
        if existing:
            queued.append(existing)
            continue
        row = CrmSyncQueue(
            meeting_id=meeting.id,
            summary_version_id=summary.id,
            action_item_id=item.id,
            idempotency_key=key,
            status="queued",
            attempts=0,
        )
        db.add(row)
        queued.append(row)
    db.flush()

    _audit(
        db,
        actor_user_ref_id,
        "crm_sync_queue",
        queued[0].id,
        "crm_sync_enqueued",
        {
            "meeting_id": str(meeting.id),
            "summary_version_id": str(summary.id),
            "crm_customer_id": crm_customer_id,
            "item_count": len(queued),
        },
    )
    return queued


def deliver_crm_sync(
    db: Session,
    meeting: Any,
    summary: SummaryVersion,
    approved_items: list[ActionItem],
    actor_user_ref_id: UUID | None,
    queued: list[CrmSyncQueue],
    settings: Settings,
    client: httpx.Client | None = None,
) -> None:
    if not queued:
        return
    crm_customer_id = resolve_crm_customer_id(db, meeting.id)
    if crm_customer_id is None:
        return
    actor = db.get(UsersRef, actor_user_ref_id) if actor_user_ref_id else None
    payload = build_sync_payload(db, meeting, summary, approved_items, crm_customer_id, actor)
    key = settings.crm_service_signing_key.get_secret_value() if settings.crm_service_signing_key else None
    if settings.crm_service_url and key and actor and actor.crm_user_id is not None:
        token = sign_assistone_service_jwt(
            {
                "crm_user_id": actor.crm_user_id,
                "email": actor.email,
                "is_admin": actor.is_admin,
                "assignee_customer_ids": [],
            },
            key,
            settings.service_jwt_ttl_seconds,
        )
        url = f"{settings.crm_service_url.rstrip('/')}/api/integrations/assistone/sync"
        try:
            if client is not None:
                response = client.post(url, json=payload, headers={"Authorization": f"Bearer {token}"})
            else:
                response = httpx.post(url, json=payload, headers={"Authorization": f"Bearer {token}"}, timeout=15.0)
            if 200 <= response.status_code < 300:
                results = response.json().get("results", {})
                now = datetime.now(timezone.utc)
                for row in queued:
                    result = results.get(row.idempotency_key, {})
                    row.status = "synced" if result.get("task_id") else "failed"
                    row.remote_task_id = str(result["task_id"]) if result.get("task_id") else None
                    row.synced_at = now if result.get("task_id") else None
                    row.attempts = (row.attempts or 0) + 1
                    if not result.get("task_id"):
                        row.last_error = "CRM did not return a task id"
                _audit(
                    db,
                    actor_user_ref_id,
                    "crm_sync_queue",
                    queued[0].id,
                    "crm_sync_delivered",
                    {"meeting_id": str(meeting.id), "crm_customer_id": crm_customer_id, "item_count": len(queued)},
                )
            else:
                for row in queued:
                    row.status = "failed"
                    row.attempts = (row.attempts or 0) + 1
                    row.last_error = f"CRM returned HTTP {response.status_code}"
                _audit(
                    db,
                    actor_user_ref_id,
                    "crm_sync_queue",
                    queued[0].id,
                    "crm_sync_failed",
                    {"meeting_id": str(meeting.id), "status_code": response.status_code},
                )
        except httpx.HTTPError as exc:
            for row in queued:
                row.status = "failed"
                row.attempts = (row.attempts or 0) + 1
                row.last_error = f"CRM unreachable: {type(exc).__name__}"
            _audit(
                db,
                actor_user_ref_id,
                "crm_sync_queue",
                queued[0].id,
                "crm_sync_failed",
                {"meeting_id": str(meeting.id), "reason": "transport_error"},
            )
        db.commit()
