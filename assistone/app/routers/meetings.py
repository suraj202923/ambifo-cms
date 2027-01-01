from typing import Any
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..errors import AssistOneError
from ..models import (
    ActionItem,
    CrmMeetingLink,
    CrmSyncQueue,
    Meeting,
    MeetingParticipant,
    SummaryVersion,
    Transcript,
    TranscriptSegment,
    UsersRef,
)
from ..security.service_auth import ServicePrincipal, get_service_principal
from ..services.capture import acknowledge_consent, attempt_capture, retry_capture
from ..services.connections import _audit
from ..services.http import get_http_client
from ..services.summarization import (
    approve_or_reject_summary,
    create_summary_version,
    edit_summary_version,
    get_latest_summary,
    list_summary_versions,
)
from ..services.transcript_review import apply_transcript_review

router = APIRouter(prefix="/api/v1")


class ConsentRequest(BaseModel):
    acknowledged: bool = False
    notice_version: str | None = None


class SegmentCorrection(BaseModel):
    seq: int
    speaker_label: str | None = None
    text: str | None = None
    start_ms: int | None = None
    end_ms: int | None = None


class TranscriptReviewRequest(BaseModel):
    segments: list[SegmentCorrection] = Field(default_factory=list)
    language: str | None = None


class SummaryGenerateRequest(BaseModel):
    force: bool = False


class ActionItemDraft(BaseModel):
    title: str = Field(min_length=1, max_length=512)
    details: str | None = None
    owner_email: str | None = None
    origin: str = Field(pattern="^(explicit|inferred)$")
    due_at: str | None = None
    segment_refs: list[int] = Field(default_factory=list)
    approval_status: str = Field(default="pending", pattern="^(pending|approved|rejected)$")


class SummaryEditRequest(BaseModel):
    summary_text: str | None = Field(default=None, min_length=1)
    decisions: list[dict] | None = None
    action_items: list[ActionItemDraft] | None = None


class ApprovalRequest(BaseModel):
    summary_version_id: UUID
    decision: str = Field(pattern="^(approve|reject)$")
    approved_action_item_ids: list[UUID] = Field(default_factory=list)
    edited_summary_text: str | None = None
    sync_to_crm: bool = False


class CrmLinkRequest(BaseModel):
    crm_customer_id: int = Field(gt=0)
    crm_opportunity_id: str | None = None
    crm_account_name: str | None = None
    crm_contact_email: str | None = None


def _current_user(db: Session, principal: ServicePrincipal) -> UsersRef | None:
    return db.execute(select(UsersRef).where(UsersRef.crm_user_id == principal.crm_user_id)).scalar_one_or_none()


def _authorize_meeting(db: Session, principal: ServicePrincipal, meeting_id: UUID) -> tuple[UsersRef | None, Meeting]:
    meeting = db.get(Meeting, meeting_id)
    if meeting is None:
        raise AssistOneError("NOT_FOUND", "Meeting not found", 404)
    if principal.is_admin:
        return _current_user(db, principal), meeting
    user = _current_user(db, principal)
    if user is None or meeting.user_ref_id != user.id:
        _audit(db, user.id if user else None, "meeting", meeting.id, "meeting_access_denied", {})
        db.commit()
        raise AssistOneError("FORBIDDEN", "Meeting access denied", 403)
    return user, meeting


def _latest_transcript(db: Session, meeting_id: UUID) -> Transcript | None:
    return db.execute(
        select(Transcript)
        .where(Transcript.meeting_id == meeting_id)
        .order_by(Transcript.fetched_at.desc(), Transcript.created_date_time.desc())
        .limit(1)
    ).scalar_one_or_none()


@router.get("/meetings")
def list_meetings(
    status: str | None = Query(default=None),
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = db.query(Meeting)
    if not principal.is_admin:
        user = _current_user(db, principal)
        if user is None:
            return []
        query = query.filter(Meeting.user_ref_id == user.id)
    if status:
        query = query.filter(Meeting.status == status)
    rows = query.order_by(Meeting.start_at.desc()).limit(200).all()
    links = db.query(CrmMeetingLink).filter(CrmMeetingLink.meeting_id.in_([row.id for row in rows])).all()
    link_map = {link.meeting_id: link.crm_customer_id for link in links}
    transcripts = {
        row.meeting_id: row
        for row in db.query(Transcript).filter(Transcript.meeting_id.in_([r.id for r in rows])).all()
    }
    return [
        {
            "id": str(row.id),
            "subject": row.subject,
            "start_at": row.start_at.isoformat(),
            "end_at": row.end_at.isoformat(),
            "status": row.status,
            "speaker_attributed": transcripts[row.id].speaker_attributed if row.id in transcripts else False,
            "crm_customer_id": link_map.get(row.id),
            "approved_summary_version": None,
            "blocked_code": row.blocked_code,
            "calendar_event_id": row.calendar_event_id,
            "capture_attempts": row.capture_attempts,
            "consent_acknowledged": row.consent_acknowledged_at is not None,
            "transcript_ready": row.id in transcripts,
        }
        for row in rows
    ]


@router.get("/meetings/{meeting_id}")
def meeting_detail(
    meeting_id: UUID,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _, meeting = _authorize_meeting(db, principal, meeting_id)
    participants = db.execute(
        select(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting.id).order_by(MeetingParticipant.email)
    ).scalars().all()
    transcript = _latest_transcript(db, meeting.id)
    summary = get_latest_summary(db, meeting.id)
    return {
        "id": str(meeting.id),
        "subject": meeting.subject,
        "start_at": meeting.start_at.isoformat(),
        "end_at": meeting.end_at.isoformat(),
        "status": meeting.status,
        "blocked_code": meeting.blocked_code,
        "capture_attempts": meeting.capture_attempts,
        "next_poll_at": meeting.next_poll_at.isoformat() if meeting.next_poll_at else None,
        "consent_acknowledged": meeting.consent_acknowledged_at is not None,
        "participants": [
            {"email": row.email, "display_name": row.display_name, "role": row.role} for row in participants
        ],
        "transcript": {
            "id": str(transcript.id),
            "content_format": transcript.content_format,
            "speaker_attributed": transcript.speaker_attributed,
            "content_sha256": transcript.content_sha256,
            "graph_transcript_id": transcript.graph_transcript_id,
            "provider_ref": transcript.provider_ref,
            "language": transcript.language,
            "review_status": transcript.review_status,
            "reviewed_at": transcript.reviewed_at.isoformat() if transcript.reviewed_at else None,
        }
        if transcript
        else None,
        "latest_summary": summary,
    }


@router.get("/meetings/{meeting_id}/transcript")
def meeting_transcript(
    meeting_id: UUID,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _, meeting = _authorize_meeting(db, principal, meeting_id)
    transcript = _latest_transcript(db, meeting.id)
    if transcript is None:
        raise AssistOneError("NOT_FOUND", "Transcript not available", 404)
    segments = db.execute(
        select(TranscriptSegment)
        .where(TranscriptSegment.transcript_id == transcript.id)
        .order_by(TranscriptSegment.seq)
    ).scalars().all()
    return {
        "transcript_id": str(transcript.id),
        "content_format": transcript.content_format,
        "speaker_attributed": transcript.speaker_attributed,
        "provider_ref": transcript.provider_ref,
        "language": transcript.language,
        "review_status": transcript.review_status,
        "reviewed_at": transcript.reviewed_at.isoformat() if transcript.reviewed_at else None,
        "segments": [
            {
                "seq": row.seq,
                "start_ms": row.start_ms,
                "end_ms": row.end_ms,
                "speaker_label": row.speaker_label,
                "speaker_confidence": row.speaker_confidence,
                "text": row.text,
                "is_edited": row.is_edited,
                "original_speaker_label": row.original_speaker_label,
                "original_text": row.original_text,
            }
            for row in segments
        ],
    }


@router.patch("/meetings/{meeting_id}/transcript/review")
def review_meeting_transcript(
    meeting_id: UUID,
    payload: TranscriptReviewRequest,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, meeting = _authorize_meeting(db, principal, meeting_id)
    transcript = _latest_transcript(db, meeting.id)
    if transcript is None:
        raise AssistOneError("NOT_FOUND", "Transcript not available", 404)
    result = apply_transcript_review(
        db,
        transcript,
        user.id if user else None,
        corrections=[segment.model_dump(exclude_unset=True) for segment in payload.segments],
        language=payload.language,
    )
    return {"transcript_id": str(transcript.id), **result}


@router.post("/meetings/{meeting_id}/consent")
def meeting_consent(
    meeting_id: UUID,
    payload: ConsentRequest,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    _, meeting = _authorize_meeting(db, principal, meeting_id)
    if not payload.acknowledged:
        raise AssistOneError("INVALID_INPUT", "Capture notice acknowledgement is required", 400)
    notice_version = payload.notice_version or settings.consent_notice_version
    if notice_version != settings.consent_notice_version:
        raise AssistOneError("INVALID_INPUT", "Unsupported consent notice version", 400)
    acknowledge_consent(db, meeting, notice_version)
    return {"status": meeting.status, "consent_acknowledged": True, "notice_version": notice_version}


@router.post("/meetings/{meeting_id}/retry")
def meeting_retry(
    meeting_id: UUID,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _, meeting = _authorize_meeting(db, principal, meeting_id)
    retry_capture(db, meeting)
    return {"status": meeting.status, "blocked_code": meeting.blocked_code}


@router.post("/meetings/{meeting_id}/capture")
async def meeting_capture(
    meeting_id: UUID,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    client: httpx.AsyncClient = Depends(get_http_client),
) -> dict[str, Any]:
    _, meeting = _authorize_meeting(db, principal, meeting_id)
    outcome = await attempt_capture(db, settings, meeting, client)
    return {"outcome": outcome, "status": meeting.status, "blocked_code": meeting.blocked_code}
@router.get("/meetings/{meeting_id}/summaries")
def meeting_summaries(
    meeting_id: UUID,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    _, meeting = _authorize_meeting(db, principal, meeting_id)
    return list_summary_versions(db, meeting.id)


@router.post("/meetings/{meeting_id}/summary/generate")
def generate_meeting_summary(
    meeting_id: UUID,
    payload: SummaryGenerateRequest,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, meeting = _authorize_meeting(db, principal, meeting_id)
    return create_summary_version(db, meeting, user.id if user else None, force=payload.force, source="manual")


@router.post("/meetings/{meeting_id}/summary/regenerate")
def regenerate_meeting_summary(
    meeting_id: UUID,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, meeting = _authorize_meeting(db, principal, meeting_id)
    return create_summary_version(db, meeting, user.id if user else None, force=True, source="regenerate")


@router.patch("/meetings/{meeting_id}/summary/{version_id}")
def edit_meeting_summary(
    meeting_id: UUID,
    version_id: UUID,
    payload: SummaryEditRequest,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, meeting = _authorize_meeting(db, principal, meeting_id)
    return edit_summary_version(
        db,
        meeting,
        version_id,
        user.id if user else None,
        summary_text=payload.summary_text,
        decisions=payload.decisions,
        action_items=[item.model_dump(exclude_unset=True) for item in payload.action_items] if payload.action_items is not None else None,
    )


@router.post("/meetings/{meeting_id}/approval")
def approve_meeting_summary(
    meeting_id: UUID,
    payload: ApprovalRequest,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    user, meeting = _authorize_meeting(db, principal, meeting_id)
    return approve_or_reject_summary(
        db,
        meeting,
        payload.summary_version_id,
        user.id if user else None,
        decision=payload.decision,
        approved_action_item_ids=[str(item_id) for item_id in payload.approved_action_item_ids],
        edited_summary_text=payload.edited_summary_text,
        sync_to_crm=payload.sync_to_crm,
        settings=settings,
    )


@router.post("/meetings/{meeting_id}/crm-link")
def link_meeting_to_crm(
    meeting_id: UUID,
    payload: CrmLinkRequest,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, meeting = _authorize_meeting(db, principal, meeting_id)
    if not principal.is_admin and payload.crm_customer_id not in principal.assignee_customer_ids:
        raise AssistOneError("FORBIDDEN", "Customer access denied", 403)
    link = db.execute(select(CrmMeetingLink).where(CrmMeetingLink.meeting_id == meeting.id)).scalar_one_or_none()
    if link is None:
        link = CrmMeetingLink(
            meeting_id=meeting.id,
            crm_customer_id=payload.crm_customer_id,
            crm_opportunity_id=payload.crm_opportunity_id,
            crm_account_name=payload.crm_account_name,
            crm_contact_email=payload.crm_contact_email,
            match_method="manual",
            linked_by_user_ref_id=user.id if user else None,
        )
        db.add(link)
        action = "crm_meeting_linked"
    else:
        link.crm_customer_id = payload.crm_customer_id
        link.crm_opportunity_id = payload.crm_opportunity_id
        link.crm_account_name = payload.crm_account_name
        link.crm_contact_email = payload.crm_contact_email
        link.match_method = "manual"
        link.linked_by_user_ref_id = user.id if user else None
        action = "crm_meeting_link_updated"
    _audit(
        db,
        user.id if user else None,
        "crm_meeting_link",
        meeting.id,
        action,
        {
            "meeting_id": str(meeting.id),
            "crm_customer_id": payload.crm_customer_id,
            "crm_opportunity_id": payload.crm_opportunity_id,
            "crm_account_name": payload.crm_account_name,
            "crm_contact_email": payload.crm_contact_email,
        },
    )
    db.commit()
    return {"meeting_id": str(meeting.id), "crm_customer_id": payload.crm_customer_id, "match_method": "manual"}


@router.delete("/meetings/{meeting_id}", status_code=204)
def delete_meeting(
    meeting_id: UUID,
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> None:
    user, meeting = _authorize_meeting(db, principal, meeting_id)
    summary_ids = db.execute(select(SummaryVersion.id).where(SummaryVersion.meeting_id == meeting.id)).scalars().all()
    transcript_ids = db.execute(select(Transcript.id).where(Transcript.meeting_id == meeting.id)).scalars().all()
    if summary_ids:
        db.query(ActionItem).filter(ActionItem.summary_version_id.in_(summary_ids)).delete(synchronize_session=False)
        db.query(CrmSyncQueue).filter(CrmSyncQueue.summary_version_id.in_(summary_ids)).delete(synchronize_session=False)
    db.query(CrmSyncQueue).filter(CrmSyncQueue.meeting_id == meeting.id).delete(synchronize_session=False)
    if transcript_ids:
        db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id.in_(transcript_ids)).delete(synchronize_session=False)
    db.query(SummaryVersion).filter(SummaryVersion.meeting_id == meeting.id).delete(synchronize_session=False)
    db.query(Transcript).filter(Transcript.meeting_id == meeting.id).delete(synchronize_session=False)
    db.query(CrmMeetingLink).filter(CrmMeetingLink.meeting_id == meeting.id).delete(synchronize_session=False)
    db.query(MeetingParticipant).filter(MeetingParticipant.meeting_id == meeting.id).delete(synchronize_session=False)
    _audit(
        db,
        user.id if user else None,
        "meeting",
        meeting.id,
        "meeting_deleted",
        {"meeting_id": str(meeting.id), "deleted_by": principal.crm_user_id},
    )
    db.delete(meeting)
    db.commit()
