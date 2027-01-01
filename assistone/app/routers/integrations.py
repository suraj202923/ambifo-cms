from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..errors import AssistOneError
from ..models import CrmMeetingLink, Meeting, SummaryVersion, UsersRef
from ..security.service_auth import ServicePrincipal, get_service_principal
from ..services.connections import _audit
from ..services.summarization import _summary_payload

router = APIRouter(prefix="/api/v1/integrations/crm", tags=["crm-integration"])


class CrmConnectRequest(BaseModel):
    crm_user_id: int | None = None
    email: str | None = None
    consent_status: str = Field(default="delegated", pattern="^(delegated|revoked)$")


def _current_user_ref(db: Session, principal: ServicePrincipal) -> UsersRef | None:
    return db.execute(select(UsersRef).where(UsersRef.crm_user_id == principal.crm_user_id)).scalar_one_or_none()


def customer_id_allowed(principal: ServicePrincipal, customer_id: int) -> bool:
    return principal.is_admin or customer_id in principal.assignee_customer_ids


def _authorize_customer(principal: ServicePrincipal, customer_id: int) -> None:
    if customer_id_allowed(principal, customer_id):
        return
    raise AssistOneError("FORBIDDEN", "Customer access denied", 403)


@router.get("/customers/{customer_id}/meetings")
def customer_meetings(
    customer_id: int,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _authorize_customer(principal, customer_id)
    user = _current_user_ref(db, principal)
    links = db.execute(select(CrmMeetingLink).where(CrmMeetingLink.crm_customer_id == customer_id)).scalars().all()
    meeting_ids = [link.meeting_id for link in links]
    if not meeting_ids:
        return {"customer_id": customer_id, "meetings": []}
    meetings = db.execute(select(Meeting).where(Meeting.id.in_(meeting_ids))).scalars().all()
    if not principal.is_admin and user is not None:
        meetings = [row for row in meetings if row.user_ref_id == user.id]
    items = []
    for meeting in meetings:
        approved = db.execute(
            select(SummaryVersion)
            .where(
                SummaryVersion.meeting_id == meeting.id,
                SummaryVersion.status == "approved",
            )
            .order_by(SummaryVersion.version.desc())
            .limit(1)
        ).scalar_one_or_none()
        items.append(
            {
                "meeting_id": str(meeting.id),
                "subject": meeting.subject,
                "start_at": meeting.start_at.isoformat() if meeting.start_at else None,
                "end_at": meeting.end_at.isoformat() if meeting.end_at else None,
                "status": meeting.status,
                "approved_summary": _summary_payload(db, approved) if approved else None,
            }
        )
    return {"customer_id": customer_id, "meetings": items}


@router.get("/meetings/{meeting_id}/approved")
def meeting_approved(
    meeting_id: UUID,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    meeting = db.get(Meeting, meeting_id)
    if meeting is None:
        raise AssistOneError("NOT_FOUND", "Meeting not found", 404)
    if not principal.is_admin:
        user = _current_user_ref(db, principal)
        link = db.execute(
            select(CrmMeetingLink).where(CrmMeetingLink.meeting_id == meeting_id)
        ).scalar_one_or_none()
        if (
            link is None
            or not customer_id_allowed(principal, link.crm_customer_id)
            or user is None
            or meeting.user_ref_id != user.id
        ):
            raise AssistOneError("FORBIDDEN", "Meeting access denied", 403)
    approved = db.execute(
        select(SummaryVersion)
        .where(SummaryVersion.meeting_id == meeting_id, SummaryVersion.status == "approved")
        .order_by(SummaryVersion.version.desc())
        .limit(1)
    ).scalar_one_or_none()
    if approved is None:
        raise AssistOneError("NOT_FOUND", "No approved summary for meeting", 404)
    payload = _summary_payload(db, approved)
    payload["action_items"] = [item for item in payload["action_items"] if item["approval_status"] == "approved"]
    return payload


@router.post("/connect")
def crm_connect(
    payload: CrmConnectRequest,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    user = db.execute(select(UsersRef).where(UsersRef.email == principal.email)).scalar_one_or_none()
    if user is None:
        user = UsersRef(
            email=principal.email,
            crm_user_id=payload.crm_user_id or principal.crm_user_id,
            is_admin=principal.is_admin,
        )
        db.add(user)
        db.flush()
    else:
        if payload.crm_user_id is not None:
            user.crm_user_id = payload.crm_user_id
        user.is_admin = principal.is_admin
    user.updated_at = datetime.now(timezone.utc)
    _audit(
        db,
        user.id,
        "users_ref",
        user.id,
        "crm_connect",
        {
            "crm_user_id": user.crm_user_id,
            "consent_status": payload.consent_status,
            "environment": settings.environment,
        },
    )
    db.commit()
    return {"user_ref_id": str(user.id), "crm_user_id": user.crm_user_id, "consent_status": payload.consent_status}
