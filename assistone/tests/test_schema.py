import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import Base, build_engine, build_session_factory
from app.models import (
    ActionItem,
    AuditEvent,
    CrmMeetingLink,
    CrmSyncQueue,
    Meeting,
    MeetingParticipant,
    MicrosoftConnection,
    OAuthState,
    SummaryVersion,
    Transcript,
    TranscriptSegment,
    UsersRef,
)
from tests.helpers import make_settings

NOW = datetime.now(timezone.utc)


class SchemaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self.tmpdir.name) / "schema.db"
        settings = make_settings(database_url=f"sqlite+pysqlite:///{db_path.as_posix()}")
        self.engine = build_engine(settings)
        Base.metadata.create_all(self.engine)
        self.factory = build_session_factory(self.engine)

    def tearDown(self) -> None:
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()
        self.tmpdir.cleanup()

    def test_full_entity_graph_persists(self) -> None:
        with self.factory() as db:
            user = UsersRef(crm_user_id=1, email="user@ambifo.com", is_admin=False)
            db.add(user)
            db.flush()

            conn = MicrosoftConnection(
                user_ref_id=user.id,
                email="user@ambifo.com",
                access_token_enc="enc-access",
                refresh_token_enc="enc-refresh",
                scopes="Calendars.Read OnlineMeetings.Read",
                expires_at=NOW + timedelta(hours=1),
            )
            db.add(conn)
            db.add(
                OAuthState(
                    state="state-1",
                    user_ref_id=user.id,
                    code_verifier="verifier",
                    redirect_uri="http://localhost/callback",
                    expires_at=NOW + timedelta(minutes=10),
                )
            )
            meeting = Meeting(
                user_ref_id=user.id,
                calendar_event_id="evt-1",
                start_at=NOW,
                end_at=NOW + timedelta(minutes=45),
            )
            db.add(meeting)
            db.flush()

            db.add(MeetingParticipant(meeting_id=meeting.id, email="client@example.com", role="required"))
            transcript = Transcript(
                meeting_id=meeting.id,
                graph_transcript_id="tr-1",
                content_format="text/vtt",
                speaker_attributed=True,
                content_sha256="a" * 64,
            )
            db.add(transcript)
            db.flush()

            segment = TranscriptSegment(
                transcript_id=transcript.id,
                seq=0,
                start_ms=0,
                end_ms=4200,
                speaker_label="Alex",
                speaker_confidence="source",
                text="We will send the revised SOW.",
            )
            db.add(segment)
            db.flush()

            summary = SummaryVersion(
                meeting_id=meeting.id,
                transcript_id=transcript.id,
                version=1,
                summary_text="Revised SOW discussed.",
                decisions_json=[{"text": "Send SOW", "origin": "explicit"}],
            )
            db.add(summary)
            db.flush()

            item = ActionItem(
                summary_version_id=summary.id,
                title="Send revised SOW",
                origin="explicit",
                segment_refs=[str(segment.id)],
            )
            db.add(item)
            db.add(
                CrmMeetingLink(
                    meeting_id=meeting.id,
                    crm_customer_id=1042,
                    match_method="exact_email",
                    linked_by_user_ref_id=user.id,
                )
            )
            db.add(
                CrmSyncQueue(
                    meeting_id=meeting.id,
                    summary_version_id=summary.id,
                    action_item_id=item.id,
                    idempotency_key=f"action_item:{item.id}",
                )
            )
            db.add(
                AuditEvent(
                    actor_user_ref_id=user.id,
                    entity_type="meeting",
                    entity_id=meeting.id,
                    action="discovered",
                    metadata_json={"calendar_event_id": "evt-1"},
                )
            )
            db.commit()

            stored = db.execute(select(Meeting)).scalar_one()
            self.assertEqual(stored.status, "DISCOVERED")
            self.assertEqual(db.execute(select(TranscriptSegment)).scalar_one().speaker_label, "Alex")

    def test_unique_constraints_enforced(self) -> None:
        with self.factory() as db:
            user = UsersRef(email="dup@ambifo.com")
            db.add(user)
            db.flush()
            db.add(Meeting(user_ref_id=user.id, calendar_event_id="evt-dup", start_at=NOW, end_at=NOW))
            db.commit()
            db.add(Meeting(user_ref_id=user.id, calendar_event_id="evt-dup", start_at=NOW, end_at=NOW))
            with self.assertRaises(IntegrityError):
                db.commit()
            db.rollback()


if __name__ == "__main__":
    unittest.main()
