from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import (
    ActionItem,
    CrmMeetingLink,
    CrmSyncQueue,
    Meeting,
    MeetingParticipant,
    SummaryVersion,
    Transcript,
    TranscriptSegment,
)
from .connections import _audit


def purge_expired_data(db: Session, settings: Settings, now: datetime | None = None) -> dict[str, int]:
    current = now or datetime.now(timezone.utc)
    meeting_cutoff = current - timedelta(days=settings.retention_days)
    # meetings fully ended before cutoff and not still active capture/review states? keep simple: ended before cutoff
    meetings = db.execute(select(Meeting).where(Meeting.end_at < meeting_cutoff)).scalars().all()
    deleted_meetings = 0
    deleted_transcripts = 0
    for meeting in meetings:
        summary_ids = db.execute(select(SummaryVersion.id).where(SummaryVersion.meeting_id == meeting.id)).scalars().all()
        transcript_ids = db.execute(select(Transcript.id).where(Transcript.meeting_id == meeting.id)).scalars().all()
        deleted_transcripts += len(transcript_ids)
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
        _audit(db, None, "meeting", meeting.id, "meeting_retention_purged", {"meeting_id": str(meeting.id), "cutoff": meeting_cutoff.isoformat()})
        db.delete(meeting)
        deleted_meetings += 1
    if deleted_meetings:
        db.commit()
    return {"deleted_meetings": deleted_meetings, "deleted_transcripts": deleted_transcripts, "cutoff_days": settings.retention_days}
