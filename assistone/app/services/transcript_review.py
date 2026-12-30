from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import AssistOneError
from ..models import Transcript, TranscriptSegment
from .connections import _audit
from .transcription import validate_language

REVIEWABLE_FIELDS = frozenset({"speaker_label", "text", "start_ms", "end_ms"})


def _validate_correction(item: dict) -> None:
    if "speaker_label" in item:
        label = item["speaker_label"]
        if not isinstance(label, str) or not label.strip() or len(label.strip()) > 255:
            raise AssistOneError("INVALID_INPUT", "Invalid speaker label", 400)
    if "text" in item:
        text = item["text"]
        if not isinstance(text, str) or not text.strip():
            raise AssistOneError("INVALID_INPUT", "Invalid segment text", 400)
    for field in ("start_ms", "end_ms"):
        if field in item:
            value = item[field]
            if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
                raise AssistOneError("INVALID_INPUT", f"Invalid {field}", 400)


def apply_transcript_review(
    db: Session,
    transcript: Transcript,
    actor_user_ref_id,
    *,
    corrections: list[dict],
    language: str | None = None,
) -> dict:
    try:
        if language is not None:
            transcript.language = validate_language(language)
        corrected_seqs: list[int] = []
        for item in corrections:
            seq = item.get("seq")
            if not isinstance(seq, int) or isinstance(seq, bool):
                raise AssistOneError("INVALID_INPUT", "Invalid segment seq", 400)
            segment = db.execute(
                select(TranscriptSegment).where(
                    TranscriptSegment.transcript_id == transcript.id,
                    TranscriptSegment.seq == seq,
                )
            ).scalar_one_or_none()
            if segment is None:
                raise AssistOneError("INVALID_INPUT", "Segment not found", 400)
            _validate_correction(item)
            original_speaker = segment.original_speaker_label if segment.is_edited else segment.speaker_label
            original_text = segment.original_text if segment.is_edited else segment.text
            changed = False
            for field in REVIEWABLE_FIELDS:
                if field in item:
                    value = item[field]
                    if field in {"speaker_label", "text"}:
                        value = value.strip()
                    if getattr(segment, field) != value:
                        setattr(segment, field, value)
                        changed = True
            start_ms = segment.start_ms
            end_ms = segment.end_ms
            if start_ms is not None and end_ms is not None and end_ms < start_ms:
                raise AssistOneError("INVALID_INPUT", "Segment end must not precede start", 400)
            if changed:
                if not segment.is_edited:
                    segment.original_speaker_label = original_speaker
                    segment.original_text = original_text
                    segment.is_edited = True
                segment.speaker_confidence = "human"
                corrected_seqs.append(seq)

        now = datetime.now(timezone.utc)
        transcript.review_status = "reviewed"
        transcript.reviewed_by_user_ref_id = actor_user_ref_id
        transcript.reviewed_at = now
        _audit(
            db,
            actor_user_ref_id,
            "transcript",
            transcript.id,
            "transcript_reviewed",
            {
                "corrected_segment_count": len(corrected_seqs),
                "corrected_seqs": corrected_seqs,
                "language_changed": language is not None,
                "review_status": "reviewed",
            },
        )
        db.commit()
    except AssistOneError:
        db.rollback()
        raise
    return {
        "review_status": transcript.review_status,
        "reviewed_at": now.isoformat(),
        "language": transcript.language,
        "corrected_seqs": corrected_seqs,
    }
