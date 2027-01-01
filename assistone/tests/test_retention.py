import unittest
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.database import Base
from app.models import AuditEvent, Meeting, Transcript, UsersRef
from app.services.retention import purge_expired_data


class RetentionTests(unittest.TestCase):
    def test_purge_expired_meeting(self):
        engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        factory = sessionmaker(bind=engine)
        settings = Settings(_env_file=None, retention_days=30)
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with factory() as db:
            user = UsersRef(crm_user_id=1, email="owner@ambifo.com", is_admin=False)
            db.add(user)
            db.flush()
            old = Meeting(user_ref_id=user.id, calendar_event_id="old", subject="old", start_at=now - timedelta(days=40), end_at=now - timedelta(days=40, hours=-1), status="APPROVED")
            fresh = Meeting(user_ref_id=user.id, calendar_event_id="fresh", subject="fresh", start_at=now - timedelta(days=5), end_at=now - timedelta(days=5, hours=-1), status="APPROVED")
            db.add_all([old, fresh])
            db.flush()
            db.add(Transcript(meeting_id=old.id, graph_transcript_id="t1", content_sha256="h", content_format="text/vtt", speaker_attributed=True, fetched_at=now))
            db.commit()
            old_id = old.id
            result = purge_expired_data(db, settings, now=now)
            self.assertEqual(result["deleted_meetings"], 1)
            self.assertEqual(result["deleted_transcripts"], 1)
            self.assertIsNone(db.get(Meeting, old_id))
            self.assertEqual(db.query(Meeting).count(), 1)
            audit = db.execute(select(AuditEvent).where(AuditEvent.action == "meeting_retention_purged")).scalar_one()
            self.assertEqual(audit.entity_id, old_id)
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
