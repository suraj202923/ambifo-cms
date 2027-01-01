from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..errors import AssistOneError
from ..models import (
    ActionItem,
    CrmSyncQueue,
    Meeting,
    MeetingParticipant,
    SummaryVersion,
    Transcript,
    TranscriptSegment,
)
from .connections import _audit
from .crm_sync import deliver_crm_sync, enqueue_crm_sync

PROMPT_VERSION = "assistone-summary-v1"
MODEL_REF_LOCAL = "assistone-local-extractive-v1"
SUMMARY_PROMPT = """You are AssistOne. Summarize the meeting transcript for CRM follow-up.
Rules:
- Use only transcript evidence; do not invent facts, owners, or dates.
- Distinguish explicit commitments from inferred suggestions.
- Return JSON with summary_text, decisions[{text,segment_refs,origin}], action_items[{title,details,owner_email,origin,due_at,segment_refs}].
- owner_email/due_at may be set only when explicitly evidenced; otherwise null.
- Every decision/action item must include segment_refs.
"""

DECISION_RE = re.compile(r"\b(decided|agreed|approved|confirmed|concluded)\b", re.I)
ACTION_RE = re.compile(r"\b(will|please|need to|follow up|send|schedule|prepare|share|review|update|call|email)\b", re.I)
EXPLICIT_OWNER_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+will\b")
DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2})(?::\d{2})?Z?)?\b")


@dataclass(frozen=True)
class GeneratedAction:
    title: str
    details: str | None
    owner_email: str | None
    origin: str
    due_at: datetime | None
    segment_refs: list[int]


@dataclass(frozen=True)
class GeneratedSummary:
    summary_text: str
    decisions: list[dict]
    action_items: list[GeneratedAction]
    model_ref: str
    prompt_version: str


def _segments(db: Session, transcript_id: UUID) -> list[TranscriptSegment]:
    return db.execute(
        select(TranscriptSegment).where(TranscriptSegment.transcript_id == transcript_id).order_by(TranscriptSegment.seq)
    ).scalars().all()


def _participant_emails(db: Session, meeting_id: UUID) -> dict[str, str]:
    rows = db.execute(select(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting_id)).scalars().all()
    mapping: dict[str, str] = {}
    for row in rows:
        email = row.email.lower()
        mapping[email] = email
        local = email.split("@", 1)[0].replace(".", " ").replace("_", " ").strip().lower()
        if local:
            mapping[local] = email
        if row.display_name:
            mapping[row.display_name.strip().lower()] = email
            first = row.display_name.strip().split()[0].lower()
            if first:
                mapping.setdefault(first, email)
    return mapping


def _extract_due_at(text: str) -> datetime | None:
    match = DATE_RE.search(text)
    if not match:
        return None
    date_part = match.group(1)
    time_part = match.group(2) or "17:00"
    try:
        return datetime.fromisoformat(f"{date_part}T{time_part}:00+00:00")
    except ValueError:
        return None


def _extract_owner_email(text: str, participant_map: dict[str, str], speaker_label: str) -> str | None:
    lower = text.lower()
    for key, email in participant_map.items():
        if "@" in key and key in lower:
            return email
    owner_match = EXPLICIT_OWNER_RE.search(text)
    if owner_match:
        name = owner_match.group(1).strip().lower()
        if name in participant_map:
            return participant_map[name]
    speaker = speaker_label.strip().lower()
    if speaker and speaker != "unknown" and speaker in participant_map and ACTION_RE.search(text):
        return participant_map[speaker]
    return None


def _normalize_origin(origin: str, owner_email: str | None, due_at: datetime | None, text: str) -> str:
    if origin not in {"explicit", "inferred"}:
        origin = "inferred"
    if due_at and not DATE_RE.search(text):
        return "inferred"
    return origin


def generate_summary_draft(db: Session, meeting: Meeting, transcript: Transcript) -> GeneratedSummary:
    segs = _segments(db, transcript.id)
    if not segs:
        raise AssistOneError("INVALID_STATE", "Transcript has no reviewable segments", 409)
    participant_map = _participant_emails(db, meeting.id)

    decisions: list[dict] = []
    actions: list[GeneratedAction] = []
    summary_lines: list[str] = []
    for seg in segs:
        text = " ".join(seg.text.split())
        if not text:
            continue
        if len(summary_lines) < 6:
            summary_lines.append(f"- {seg.speaker_label}: {text[:220]}")
        if DECISION_RE.search(text):
            decisions.append({"text": text[:500], "segment_refs": [seg.seq], "origin": "explicit"})
        if ACTION_RE.search(text):
            owner_email = _extract_owner_email(text, participant_map, seg.speaker_label)
            due_at = _extract_due_at(text)
            explicit_owner = bool(EXPLICIT_OWNER_RE.search(text) or (owner_email and owner_email.lower() in text.lower()))
            explicit_due = due_at is not None
            origin = "explicit" if (explicit_owner or explicit_due) else "inferred"
            if not explicit_owner:
                owner_email = None
            if not explicit_due:
                due_at = None
            origin = _normalize_origin(origin, owner_email, due_at, text)
            actions.append(
                GeneratedAction(
                    title=text[:160],
                    details=text[:1000],
                    owner_email=owner_email,
                    origin=origin,
                    due_at=due_at,
                    segment_refs=[seg.seq],
                )
            )

    if not decisions:
        decisions = [{"text": "No explicit decisions detected; review transcript.", "segment_refs": [segs[0].seq], "origin": "inferred"}]
    if not actions:
        actions = [
            GeneratedAction(
                title="Review meeting transcript and confirm follow-ups",
                details="No explicit action items detected by AssistOne. Confirm next steps manually.",
                owner_email=None,
                origin="inferred",
                due_at=None,
                segment_refs=[segs[0].seq],
            )
        ]

    subject = meeting.subject or "Meeting"
    summary_text = (
        f"Summary for {subject}\n"
        f"- Participants/source: Microsoft Teams transcript ({'speaker-attributed' if transcript.speaker_attributed else 'speaker attribution unavailable'}).\n"
        + "\n".join(summary_lines[:6])
        + "\n- Decisions and action items require human review before CRM sync."
    )
    return GeneratedSummary(
        summary_text=summary_text[:8000],
        decisions=decisions[:20],
        action_items=actions[:20],
        model_ref=MODEL_REF_LOCAL,
        prompt_version=PROMPT_VERSION,
    )


def _next_version(db: Session, meeting_id: UUID) -> int:
    current = db.execute(select(func.max(SummaryVersion.version)).where(SummaryVersion.meeting_id == meeting_id)).scalar_one()
    return int(current or 0) + 1


def _validate_action_item_payload(item: dict, valid_seqs: set[int]) -> dict:
    title = str(item.get("title") or "").strip()
    if not title:
        raise AssistOneError("INVALID_INPUT", "Action item title is required", 400)
    origin = item.get("origin")
    if origin not in {"explicit", "inferred"}:
        raise AssistOneError("INVALID_INPUT", "Action item origin must be explicit or inferred", 400)
    owner_email = item.get("owner_email")
    if owner_email is not None:
        if not isinstance(owner_email, str) or "@" not in owner_email:
            raise AssistOneError("INVALID_INPUT", "Invalid action item owner email", 400)
        owner_email = owner_email.strip().lower()
    due_at = item.get("due_at")
    parsed_due = None
    if due_at is not None:
        if not isinstance(due_at, str):
            raise AssistOneError("INVALID_INPUT", "Invalid due_at", 400)
        try:
            parsed_due = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise AssistOneError("INVALID_INPUT", "Invalid due_at", 400) from exc
        if parsed_due.tzinfo is None:
            parsed_due = parsed_due.replace(tzinfo=timezone.utc)
    refs = item.get("segment_refs") or []
    if not isinstance(refs, list) or not refs:
        raise AssistOneError("INVALID_INPUT", "Action item segment_refs are required", 400)
    cleaned_refs: list[int] = []
    for ref in refs:
        if not isinstance(ref, int) or isinstance(ref, bool) or ref not in valid_seqs:
            raise AssistOneError("INVALID_INPUT", "Action item segment_refs must reference transcript segments", 400)
        cleaned_refs.append(ref)
    approval_status = item.get("approval_status") or "pending"
    if approval_status not in {"pending", "approved", "rejected"}:
        raise AssistOneError("INVALID_INPUT", "Invalid action item approval status", 400)
    details = item.get("details")
    if details is not None and not isinstance(details, str):
        raise AssistOneError("INVALID_INPUT", "Invalid action item details", 400)
    return {
        "title": title[:512],
        "details": details[:4000] if details else None,
        "owner_email": owner_email,
        "origin": origin,
        "due_at": parsed_due,
        "segment_refs": cleaned_refs,
        "approval_status": approval_status,
    }


def _validate_decisions(decisions: list[dict], valid_seqs: set[int]) -> list[dict]:
    cleaned: list[dict] = []
    for item in decisions:
        if not isinstance(item, dict):
            raise AssistOneError("INVALID_INPUT", "Decision must be an object", 400)
        text = str(item.get("text") or "").strip()
        if not text:
            raise AssistOneError("INVALID_INPUT", "Decision text is required", 400)
        origin = item.get("origin") or "inferred"
        if origin not in {"explicit", "inferred"}:
            raise AssistOneError("INVALID_INPUT", "Decision origin must be explicit or inferred", 400)
        refs = item.get("segment_refs") or []
        if not isinstance(refs, list) or not refs or any(not isinstance(r, int) or isinstance(r, bool) or r not in valid_seqs for r in refs):
            raise AssistOneError("INVALID_INPUT", "Decision segment_refs must reference transcript segments", 400)
        cleaned.append({"text": text[:1000], "origin": origin, "segment_refs": refs})
    return cleaned


def _summary_payload(db: Session, summary: SummaryVersion) -> dict:
    items = db.execute(select(ActionItem).where(ActionItem.summary_version_id == summary.id).order_by(ActionItem.id)).scalars().all()
    return {
        "id": str(summary.id),
        "meeting_id": str(summary.meeting_id),
        "transcript_id": str(summary.transcript_id),
        "version": summary.version,
        "status": summary.status,
        "summary_text": summary.summary_text,
        "decisions": summary.decisions_json or [],
        "action_items": [
            {
                "id": str(item.id),
                "title": item.title,
                "details": item.details,
                "owner_email": item.owner_email,
                "origin": item.origin,
                "due_at": (item.due_at.replace(tzinfo=timezone.utc) if item.due_at.tzinfo is None else item.due_at).isoformat()
                if item.due_at
                else None,
                "segment_refs": item.segment_refs or [],
                "approval_status": item.approval_status,
            }
            for item in items
        ],
        "model_ref": summary.model_ref,
        "prompt_version": summary.prompt_version,
        "approved_at": summary.approved_at.isoformat() if summary.approved_at else None,
    }


def _latest_transcript(db: Session, meeting_id: UUID) -> Transcript | None:
    return db.execute(
        select(Transcript).where(Transcript.meeting_id == meeting_id).order_by(Transcript.fetched_at.desc(), Transcript.created_date_time.desc()).limit(1)
    ).scalar_one_or_none()


def _get_summary(db: Session, meeting_id: UUID, summary_version_id: UUID) -> SummaryVersion:
    summary = db.execute(
        select(SummaryVersion).where(SummaryVersion.id == summary_version_id, SummaryVersion.meeting_id == meeting_id)
    ).scalar_one_or_none()
    if summary is None:
        raise AssistOneError("NOT_FOUND", "Summary version not found", 404)
    return summary


def create_summary_version(
    db: Session,
    meeting: Meeting,
    actor_user_ref_id: UUID | None,
    *,
    force: bool = False,
    source: str = "manual",
) -> dict:
    transcript = _latest_transcript(db, meeting.id)
    if transcript is None:
        raise AssistOneError("INVALID_STATE", "Transcript is required before summarization", 409)
    latest = db.execute(
        select(SummaryVersion).where(SummaryVersion.meeting_id == meeting.id).order_by(SummaryVersion.version.desc()).limit(1)
    ).scalar_one_or_none()
    if latest and latest.status in {"draft", "review_required"} and not force:
        return _summary_payload(db, latest)

    generated = generate_summary_draft(db, meeting, transcript)
    version = SummaryVersion(
        meeting_id=meeting.id,
        transcript_id=transcript.id,
        version=_next_version(db, meeting.id),
        status="review_required",
        summary_text=generated.summary_text,
        decisions_json=generated.decisions,
        model_ref=generated.model_ref,
        prompt_version=generated.prompt_version,
    )
    db.add(version)
    db.flush()
    segs = _segments(db, transcript.id)
    valid_seqs = {seg.seq for seg in segs}
    for item in generated.action_items:
        payload = _validate_action_item_payload(
            {
                "title": item.title,
                "details": item.details,
                "owner_email": item.owner_email,
                "origin": item.origin,
                "due_at": item.due_at.isoformat() if item.due_at else None,
                "segment_refs": item.segment_refs,
                "approval_status": "pending",
            },
            valid_seqs,
        )
        db.add(ActionItem(summary_version_id=version.id, **payload))

    meeting.status = "REVIEW_REQUIRED"
    meeting.blocked_code = None
    meeting.updated_at = datetime.now(timezone.utc)
    _audit(
        db,
        actor_user_ref_id,
        "summary_version",
        version.id,
        "summary_generated",
        {
            "meeting_id": str(meeting.id),
            "version": version.version,
            "source": source,
            "model_ref": version.model_ref,
            "prompt_version": version.prompt_version,
            "action_item_count": len(generated.action_items),
        },
    )
    db.commit()
    db.refresh(version)
    return _summary_payload(db, version)


def edit_summary_version(
    db: Session,
    meeting: Meeting,
    summary_version_id: UUID,
    actor_user_ref_id: UUID | None,
    *,
    summary_text: str | None,
    decisions: list[dict] | None,
    action_items: list[dict] | None,
) -> dict:
    summary = _get_summary(db, meeting.id, summary_version_id)
    if summary.status in {"approved", "rejected", "superseded"}:
        raise AssistOneError("INVALID_STATE", "Approved or closed summary versions cannot be edited", 409)
    transcript = db.get(Transcript, summary.transcript_id)
    if transcript is None:
        raise AssistOneError("INVALID_STATE", "Transcript missing for summary version", 409)
    valid_seqs = {seg.seq for seg in _segments(db, transcript.id)}
    if summary_text is not None:
        summary.summary_text = summary_text.strip()
    if decisions is not None:
        summary.decisions_json = _validate_decisions(decisions, valid_seqs)
    if action_items is not None:
        db.query(ActionItem).filter(ActionItem.summary_version_id == summary.id).delete()
        for item in action_items:
            db.add(ActionItem(summary_version_id=summary.id, **_validate_action_item_payload(item, valid_seqs)))
    summary.status = "review_required"
    meeting.status = "REVIEW_REQUIRED"
    meeting.updated_at = datetime.now(timezone.utc)
    _audit(
        db,
        actor_user_ref_id,
        "summary_version",
        summary.id,
        "summary_edited",
        {"meeting_id": str(meeting.id), "version": summary.version},
    )
    db.commit()
    db.refresh(summary)
    return _summary_payload(db, summary)


def approve_or_reject_summary(
    db: Session,
    meeting: Meeting,
    summary_version_id: UUID,
    actor_user_ref_id: UUID | None,
    *,
    decision: str,
    approved_action_item_ids: list[str],
    edited_summary_text: str | None,
    sync_to_crm: bool,
    settings: Settings,
    client: httpx.Client | None = None,
) -> dict:
    summary = _get_summary(db, meeting.id, summary_version_id)
    if summary.status == "approved":
        raise AssistOneError("INVALID_STATE", "Summary version is already approved", 409)
    if summary.status in {"rejected", "superseded"}:
        raise AssistOneError("INVALID_STATE", "Summary version is closed", 409)
    if edited_summary_text is not None:
        summary.summary_text = edited_summary_text.strip()

    items = db.execute(select(ActionItem).where(ActionItem.summary_version_id == summary.id)).scalars().all()
    approved_ids = {str(item_id) for item_id in approved_action_item_ids}
    known_ids = {str(item.id) for item in items}
    unknown = approved_ids - known_ids
    if unknown:
        raise AssistOneError("INVALID_INPUT", "Unknown approved action item id", 400)

    now = datetime.now(timezone.utc)
    if decision == "approve":
        summary.status = "approved"
        summary.approved_by_user_ref_id = actor_user_ref_id
        summary.approved_at = now
        for item in items:
            item.approval_status = "approved" if str(item.id) in approved_ids else "rejected"
        db.query(SummaryVersion).filter(
            SummaryVersion.meeting_id == meeting.id,
            SummaryVersion.id != summary.id,
            SummaryVersion.status.in_(["draft", "review_required"]),
        ).update({SummaryVersion.status: "superseded"}, synchronize_session=False)
        meeting.status = "APPROVED"
        meeting.blocked_code = None
        action = "summary_approved"
    else:
        summary.status = "rejected"
        summary.approved_at = now
        summary.approved_by_user_ref_id = actor_user_ref_id
        for item in items:
            item.approval_status = "rejected"
        meeting.status = "REVIEW_REQUIRED"
        action = "summary_rejected"

    meeting.updated_at = now
    crm_sync_queue_id = None
    queued: list[CrmSyncQueue] = []
    approved_items = [item for item in items if str(item.id) in approved_ids]
    if sync_to_crm and decision != "approve":
        raise AssistOneError("INVALID_STATE", "Only approved summaries can be synced to CRM", 409)
    if sync_to_crm and decision == "approve":
        queued = enqueue_crm_sync(db, meeting, summary, approved_items, actor_user_ref_id)
        crm_sync_queue_id = str(queued[0].id) if queued else None
    _audit(
        db,
        actor_user_ref_id,
        "summary_version",
        summary.id,
        action,
        {
            "meeting_id": str(meeting.id),
            "version": summary.version,
            "approved_action_item_count": len(approved_ids),
            "sync_to_crm_requested": sync_to_crm,
            "crm_sync_enqueued": bool(queued),
        },
    )
    db.commit()
    db.refresh(summary)
    if queued:
        deliver_crm_sync(db, meeting, summary, approved_items, actor_user_ref_id, queued, settings, client)
    payload = _summary_payload(db, summary)
    payload["crm_sync_queue_id"] = crm_sync_queue_id
    return payload


def list_summary_versions(db: Session, meeting_id: UUID) -> list[dict]:
    rows = db.execute(
        select(SummaryVersion).where(SummaryVersion.meeting_id == meeting_id).order_by(SummaryVersion.version.desc())
    ).scalars().all()
    return [_summary_payload(db, row) for row in rows]


def get_latest_summary(db: Session, meeting_id: UUID) -> dict | None:
    row = db.execute(
        select(SummaryVersion).where(SummaryVersion.meeting_id == meeting_id).order_by(SummaryVersion.version.desc()).limit(1)
    ).scalar_one_or_none()
    return _summary_payload(db, row) if row else None

