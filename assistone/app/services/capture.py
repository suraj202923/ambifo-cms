from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..errors import AssistOneError
from ..logging import get_logger, log_event
from ..models import Meeting, Transcript, TranscriptSegment
from .connections import _audit, _find_connection, cancel_pending_capture, get_valid_access_token
from .graph_transcripts import (
    content_sha256,
    fetch_transcript_content,
    list_transcripts,
)
from .transcription import normalize_transcript

logger = get_logger("assistone.capture")

CAPTURE_STATES = frozenset(
    {"DISCOVERED", "ELIGIBILITY_CHECK", "AWAITING_TRANSCRIPT", "CAPTURE_BLOCKED", "CAPTURE_FAILED"}
)
RETRYABLE_CAPTURE_STATUSES = frozenset({"CAPTURE_BLOCKED", "CAPTURE_FAILED"})
MAX_BACKOFF_SECONDS = 3600


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def capture_backoff_seconds(settings: Settings, attempts: int) -> int:
    return min(settings.capture_retry_base_seconds * (2 ** max(0, attempts - 1)), MAX_BACKOFF_SECONDS)


def _set_state(
    db: Session,
    meeting: Meeting,
    status: str,
    *,
    blocked_code: str | None = None,
    next_poll_at: datetime | None = None,
    action: str | None = None,
    metadata: dict | None = None,
) -> None:
    meeting.status = status
    meeting.blocked_code = blocked_code
    meeting.next_poll_at = next_poll_at
    meeting.updated_at = datetime.now(timezone.utc)
    if action:
        _audit(db, meeting.user_ref_id, "meeting", meeting.id, action, metadata or {})


def acknowledge_consent(db: Session, meeting: Meeting, notice_version: str) -> None:
    now = datetime.now(timezone.utc)
    if meeting.consent_acknowledged_at is None:
        meeting.consent_acknowledged_at = now
    resumed = meeting.status == "CAPTURE_BLOCKED" and meeting.blocked_code == "CONSENT_REQUIRED"
    if resumed:
        _set_state(db, meeting, "ELIGIBILITY_CHECK", next_poll_at=now)
    meeting.updated_at = now
    _audit(
        db,
        meeting.user_ref_id,
        "meeting",
        meeting.id,
        "consent_acknowledged",
        {"notice_version": notice_version, "resumed": resumed},
    )
    db.commit()


def retry_capture(db: Session, meeting: Meeting, now: datetime | None = None) -> None:
    if meeting.status not in RETRYABLE_CAPTURE_STATUSES:
        raise AssistOneError("INVALID_STATE", "Meeting is not in a retryable capture state", 409)
    current = _as_utc(now or datetime.now(timezone.utc))
    previous_status = meeting.status
    meeting.capture_attempts = 0
    _set_state(
        db,
        meeting,
        "ELIGIBILITY_CHECK",
        next_poll_at=current,
        action="capture_retry_requested",
        metadata={"previous_status": previous_status},
    )
    db.commit()


def prepare_due_meetings(db: Session, settings: Settings, now: datetime) -> list[Meeting]:
    current = _as_utc(now)
    candidates = db.execute(
        select(Meeting)
        .where(Meeting.status.in_(CAPTURE_STATES))
        .order_by(Meeting.end_at, Meeting.id)
        .limit(settings.capture_batch_size * 2)
    ).scalars().all()
    due: list[Meeting] = []
    for meeting in candidates:
        if meeting.next_poll_at is not None and _as_utc(meeting.next_poll_at) > current:
            continue
        if meeting.status == "DISCOVERED":
            if not meeting.online_meeting_id:
                _set_state(
                    db,
                    meeting,
                    "NOT_ELIGIBLE",
                    blocked_code="ONLINE_MEETING_NOT_FOUND",
                    next_poll_at=None,
                    action="capture_not_eligible",
                    metadata={"code": "ONLINE_MEETING_NOT_FOUND"},
                )
                continue
            end_at = _as_utc(meeting.end_at)
            if end_at > current:
                _set_state(db, meeting, "ELIGIBILITY_CHECK", next_poll_at=end_at + timedelta(seconds=5))
                continue
            _set_state(db, meeting, "ELIGIBILITY_CHECK", next_poll_at=current)
        due.append(meeting)
        if len(due) >= settings.capture_batch_size:
            break
    db.commit()
    return due


async def attempt_capture(
    db: Session,
    settings: Settings,
    meeting: Meeting,
    client: httpx.AsyncClient,
    now: datetime | None = None,
) -> str:
    current = _as_utc(now or datetime.now(timezone.utc))
    if meeting.status not in CAPTURE_STATES:
        return "skipped"
    end_at = _as_utc(meeting.end_at)
    if end_at > current:
        _set_state(db, meeting, "ELIGIBILITY_CHECK", next_poll_at=end_at + timedelta(seconds=5))
        db.commit()
        return "skipped"
    if current - end_at > timedelta(hours=settings.capture_window_hours):
        _set_state(
            db,
            meeting,
            "CAPTURE_FAILED",
            blocked_code="CAPTURE_WINDOW_EXPIRED",
            next_poll_at=None,
            action="capture_window_expired",
            metadata={"capture_window_hours": settings.capture_window_hours},
        )
        db.commit()
        return "failed"
    if not meeting.online_meeting_id:
        _set_state(
            db,
            meeting,
            "NOT_ELIGIBLE",
            blocked_code="ONLINE_MEETING_NOT_FOUND",
            next_poll_at=None,
            action="capture_not_eligible",
            metadata={"code": "ONLINE_MEETING_NOT_FOUND"},
        )
        db.commit()
        return "blocked"
    if meeting.consent_acknowledged_at is None:
        _set_state(
            db,
            meeting,
            "CAPTURE_BLOCKED",
            blocked_code="CONSENT_REQUIRED",
            next_poll_at=None,
            action="capture_blocked",
            metadata={"code": "CONSENT_REQUIRED"},
        )
        db.commit()
        return "blocked"

    connection = _find_connection(db, meeting.user_ref_id)
    if connection is None or connection.status != "active":
        cancel_pending_capture(db, meeting.user_ref_id, "CONSENT_ERROR", target_status="CAPTURE_BLOCKED")
        _set_state(
            db,
            meeting,
            "CAPTURE_BLOCKED",
            blocked_code="CONSENT_ERROR",
            next_poll_at=None,
            action="capture_blocked",
            metadata={"code": "CONSENT_ERROR"},
        )
        db.commit()
        return "blocked"

    try:
        access_token = await get_valid_access_token(db, settings, connection, client)
        transcripts = await list_transcripts(settings, meeting.online_meeting_id, access_token, client)
        if not transcripts:
            attempts = meeting.capture_attempts + 1
            meeting.capture_attempts = attempts
            _set_state(
                db,
                meeting,
                "AWAITING_TRANSCRIPT",
                next_poll_at=current + timedelta(seconds=capture_backoff_seconds(settings, attempts)),
                action="transcript_poll",
                metadata={"attempt": attempts},
            )
            db.commit()
            return "awaiting"

        latest = max(
            transcripts,
            key=lambda item: item.end_date_time or item.created_date_time or datetime.min.replace(tzinfo=timezone.utc),
        )
        content = await fetch_transcript_content(settings, meeting.online_meeting_id, latest, access_token, client)
        digest = content_sha256(content.content)
        normalized = normalize_transcript(content.content, content.content_format)
        existing = db.execute(
            select(Transcript).where(
                Transcript.meeting_id == meeting.id,
                Transcript.graph_transcript_id == latest.graph_transcript_id,
                Transcript.content_sha256 == digest,
            )
        ).scalar_one_or_none()
        if existing is None:
            transcript = Transcript(
                meeting_id=meeting.id,
                graph_transcript_id=latest.graph_transcript_id,
                call_id=latest.call_id,
                content_correlation_id=latest.content_correlation_id,
                content_format=content.content_format,
                speaker_attributed=content.speaker_attributed,
                content_sha256=digest,
                provider_ref=normalized.provider_ref,
                language=normalized.language,
            )
            db.add(transcript)
            db.flush()
            for seq, segment in enumerate(normalized.segments, start=1):
                db.add(
                    TranscriptSegment(
                        transcript_id=transcript.id,
                        seq=seq,
                        start_ms=segment.start_ms,
                        end_ms=segment.end_ms,
                        speaker_label=segment.speaker_label,
                        speaker_confidence=segment.speaker_confidence,
                        text=segment.text,
                    )
                )
            transcript_id = str(transcript.id)
            segment_count = len(normalized.segments)
        else:
            transcript_id = str(existing.id)
            segment_count = db.execute(
                select(func.count()).select_from(TranscriptSegment).where(TranscriptSegment.transcript_id == existing.id)
            ).scalar_one()
        _set_state(
            db,
            meeting,
            "TRANSCRIPT_READY",
            next_poll_at=None,
            action="transcript_fetched",
            metadata={
                "transcript_id": transcript_id,
                "provider_ref": normalized.provider_ref,
                "language": normalized.language,
                "content_format": content.content_format,
                "speaker_attributed": content.speaker_attributed,
                "segment_count": segment_count,
                "warning_count": len(normalized.warnings),
                "content_sha256": digest,
            },
        )
        db.commit()
        return "ready"
    except AssistOneError as exc:
        if exc.code == "CAPTURE_BLOCKED":
            code = exc.inner_code or "CAPTURE_BLOCKED"
            _set_state(
                db,
                meeting,
                "CAPTURE_BLOCKED",
                blocked_code=code,
                next_poll_at=None,
                action="capture_blocked",
                metadata={"code": code},
            )
            db.commit()
            log_event(logger, 30, "capture_blocked", code=code)
            return "blocked"
        if exc.code == "CONSENT_ERROR":
            cancel_pending_capture(db, meeting.user_ref_id, "CONSENT_ERROR", target_status="CAPTURE_BLOCKED")
            _set_state(
                db,
                meeting,
                "CAPTURE_BLOCKED",
                blocked_code="CONSENT_ERROR",
                next_poll_at=None,
                action="capture_blocked",
                metadata={"code": "CONSENT_ERROR"},
            )
            db.commit()
            return "blocked"
        attempts = meeting.capture_attempts + 1
        meeting.capture_attempts = attempts
        exhausted = attempts >= settings.capture_max_attempts
        _set_state(
            db,
            meeting,
            "CAPTURE_FAILED",
            blocked_code="RETRY_EXHAUSTED" if exhausted else None,
            next_poll_at=None if exhausted else current + timedelta(seconds=capture_backoff_seconds(settings, attempts)),
            action="capture_failed",
            metadata={"code": exc.code, "attempt": attempts},
        )
        db.commit()
        log_event(logger, 30, "capture_failed", code=exc.code, attempt=attempts)
        return "failed"


async def run_capture_tick(
    db: Session,
    settings: Settings,
    client: httpx.AsyncClient,
    now: datetime | None = None,
) -> dict[str, int]:
    current = _as_utc(now or datetime.now(timezone.utc))
    due = prepare_due_meetings(db, settings, current)
    counts = {"processed": len(due), "ready": 0, "awaiting": 0, "blocked": 0, "failed": 0, "skipped": 0}
    for meeting in due:
        outcome = await attempt_capture(db, settings, meeting, client, current)
        if outcome in counts:
            counts[outcome] += 1
    return counts
