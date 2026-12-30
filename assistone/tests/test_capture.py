import asyncio
import json
import unittest
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select

from app.models import AuditEvent, Meeting, MicrosoftConnection, Transcript, TranscriptSegment
from app.services.capture import attempt_capture, run_capture_tick
from app.services.graph_transcripts import resolve_online_meeting

from .phase5_helpers import (
    ATTRIBUTED_VTT,
    UNATTRIBUTED_TEXT,
    make_capture_harness,
    seed_capture_meeting,
)


class CaptureServiceTests(unittest.TestCase):
    def _client(self, handler) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(handler))

    def test_online_meeting_resolution_and_attributed_transcript(self) -> None:
        calls: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request.url.path + "?" + request.url.query.decode("utf-8"))
            if request.url.path == "/v1.0/me/onlineMeetings":
                filter_value = request.url.params.get("$filter", "")
                self.assertIn("JoinWebUrl eq", filter_value)
                self.assertIn("''", filter_value)
                return httpx.Response(200, json={"value": [{"id": "online-42"}]})
            if request.url.path == "/v1.0/me/onlineMeetings/online-42/transcripts":
                return httpx.Response(
                    200,
                    json={
                        "value": [
                            {
                                "id": "tr-1",
                                "callId": "call-1",
                                "contentCorrelationId": "corr-1",
                                "createdDateTime": "2026-12-30T15:00:00Z",
                                "endDateTime": "2026-12-30T14:45:00Z",
                            }
                        ]
                    },
                )
            if request.url.path == "/v1.0/me/onlineMeetings/online-42/transcripts/tr-1/content":
                self.assertEqual(request.headers.get("accept"), "text/vtt")
                return httpx.Response(200, text=ATTRIBUTED_VTT)
            return httpx.Response(404)

        harness = make_capture_harness(handler)
        try:
            meeting_id = seed_capture_meeting(harness, online_meeting_id="online-42")
            with harness.factory() as db:
                meeting = db.get(Meeting, meeting_id)
                async def run():
                    async with self._client(handler) as client:
                        return await attempt_capture(db, harness.settings, meeting, client)
                outcome = asyncio.run(run())
            self.assertEqual(outcome, "ready")
            self.assertEqual(len(calls), 2)

            with harness.factory() as db:
                meeting = db.get(Meeting, meeting_id)
                self.assertEqual(meeting.status, "TRANSCRIPT_READY")
                self.assertIsNone(meeting.blocked_code)
                transcript = db.execute(select(Transcript)).scalar_one()
                self.assertEqual(transcript.graph_transcript_id, "tr-1")
                self.assertEqual(transcript.call_id, "call-1")
                self.assertEqual(transcript.content_format, "text/vtt")
                self.assertTrue(transcript.speaker_attributed)
                segments = db.execute(
                    select(TranscriptSegment).where(TranscriptSegment.transcript_id == transcript.id).order_by(TranscriptSegment.seq)
                ).scalars().all()
                self.assertEqual(len(segments), 2)
                self.assertEqual(segments[0].speaker_label, "Alice Smith")
                self.assertEqual(segments[0].start_ms, 1000)
                self.assertEqual(segments[1].speaker_label, "Bob Jones")
                audit = db.execute(
                    select(AuditEvent).where(AuditEvent.action == "transcript_fetched")
                ).scalar_one()
                self.assertEqual(audit.metadata_json["speaker_attributed"], True)
                self.assertNotIn("renewal", json.dumps(audit.metadata_json))
                self.assertNotIn("access-secret", json.dumps(audit.metadata_json))
        finally:
            harness.close()

    def test_resolve_online_meeting_escapes_odata_quotes(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            filter_value = request.url.params.get("$filter", "")
            self.assertIn("JoinWebUrl eq 'https://teams.microsoft.com/l/meetup-join/19''3Ameeting''40thread.v2/0'", filter_value)
            return httpx.Response(200, json={"value": [{"id": "online-99"}]})

        harness = make_capture_harness(handler)
        try:
            async def run():
                async with self._client(handler) as client:
                    return await resolve_online_meeting(
                        harness.settings,
                        "https://teams.microsoft.com/l/meetup-join/19'3Ameeting'40thread.v2/0",
                        "access",
                        client,
                    )
            self.assertEqual(asyncio.run(run()), "online-99")
        finally:
            harness.close()

    def test_speaker_attribution_denied_falls_back_to_unattributed(self) -> None:
        content_attempts = {"count": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts":
                return httpx.Response(200, json={"value": [{"id": "tr-fallback"}]})
            if request.url.path.endswith("/transcripts/tr-fallback/content"):
                content_attempts["count"] += 1
                if request.headers.get("accept") == "text/vtt":
                    return httpx.Response(
                        403,
                        json={"error": {"code": "SpeakerAttributionNotAllowed", "message": "denied"}},
                    )
                self.assertEqual(
                    request.headers.get("accept"), "application/vnd.microsoft.graph.transcript+text"
                )
                return httpx.Response(200, text=UNATTRIBUTED_TEXT)
            return httpx.Response(404)

        harness = make_capture_harness(handler)
        try:
            meeting_id = seed_capture_meeting(harness)
            with harness.factory() as db:
                meeting = db.get(Meeting, meeting_id)
                async def run():
                    async with self._client(handler) as client:
                        return await attempt_capture(db, harness.settings, meeting, client)
                self.assertEqual(asyncio.run(run()), "ready")
            self.assertEqual(content_attempts["count"], 2)

            with harness.factory() as db:
                self.assertEqual(db.get(Meeting, meeting_id).status, "TRANSCRIPT_READY")
                transcript = db.execute(select(Transcript)).scalar_one()
                self.assertEqual(transcript.content_format, "application/vnd.microsoft.graph.transcript+text")
                self.assertFalse(transcript.speaker_attributed)
                segments = db.execute(select(TranscriptSegment)).scalars().all()
                self.assertEqual(len(segments), 2)
                self.assertTrue(all(seg.speaker_label == "Unknown" for seg in segments))
                self.assertTrue(all(seg.speaker_confidence == "unknown" for seg in segments))
        finally:
            harness.close()

    def test_graph_transcripts_disabled_blocks_without_retry_storm(self) -> None:
        calls = {"count": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts":
                calls["count"] += 1
                return httpx.Response(
                    403,
                    json={"error": {"innerError": {"code": "GraphAccessToTranscriptsDisabled"}}},
                )
            return httpx.Response(404)

        harness = make_capture_harness(handler)
        try:
            meeting_id = seed_capture_meeting(harness)
            with harness.factory() as db:
                meeting = db.get(Meeting, meeting_id)
                async def run():
                    async with self._client(handler) as client:
                        return await attempt_capture(db, harness.settings, meeting, client)
                self.assertEqual(asyncio.run(run()), "blocked")
            self.assertEqual(calls["count"], 1)
            with harness.factory() as db:
                meeting = db.get(Meeting, meeting_id)
                self.assertEqual(meeting.status, "CAPTURE_BLOCKED")
                self.assertEqual(meeting.blocked_code, "GraphAccessToTranscriptsDisabled")
                self.assertEqual(meeting.capture_attempts, 0)
                self.assertIsNone(meeting.next_poll_at)
        finally:
            harness.close()

    def test_invalid_grant_sets_consent_error_and_cancels_pending_jobs(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/oauth2/v2.0/token":
                return httpx.Response(400, json={"error": "invalid_grant", "error_description": "expired"})
            return httpx.Response(404)

        harness = make_capture_harness(handler)
        try:
            first_id = seed_capture_meeting(harness, calendar_event_id="evt-1")
            second_id = seed_capture_meeting(harness, calendar_event_id="evt-2")
            with harness.factory() as db:
                connection = db.execute(select(MicrosoftConnection)).scalar_one()
                connection.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
                db.commit()
                meeting = db.get(Meeting, first_id)
                async def run():
                    async with self._client(handler) as client:
                        return await attempt_capture(db, harness.settings, meeting, client)
                self.assertEqual(asyncio.run(run()), "blocked")

            with harness.factory() as db:
                self.assertEqual(db.get(Meeting, first_id).blocked_code, "CONSENT_ERROR")
                self.assertEqual(db.get(Meeting, second_id).status, "CAPTURE_BLOCKED")
                self.assertEqual(db.get(Meeting, second_id).blocked_code, "CONSENT_ERROR")
        finally:
            harness.close()

    def test_unassociated_online_meeting_is_not_eligible_without_graph_calls(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise AssertionError(f"Unexpected Graph request: {request.url}")

        harness = make_capture_harness(handler)
        try:
            meeting_id = seed_capture_meeting(harness, online_meeting_id=None)
            with harness.factory() as db:
                meeting = db.get(Meeting, meeting_id)
                async def run():
                    async with self._client(handler) as client:
                        return await attempt_capture(db, harness.settings, meeting, client)
                self.assertEqual(asyncio.run(run()), "blocked")
            with harness.factory() as db:
                meeting = db.get(Meeting, meeting_id)
                self.assertEqual(meeting.status, "NOT_ELIGIBLE")
                self.assertEqual(meeting.blocked_code, "ONLINE_MEETING_NOT_FOUND")
        finally:
            harness.close()

    def test_late_transcript_backoff_succeeds_without_duplicates(self) -> None:
        calls = {"transcripts": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if path == "/v1.0/me/onlineMeetings/online-1/transcripts":
                calls["transcripts"] += 1
                if calls["transcripts"] == 1:
                    return httpx.Response(200, json={"value": []})
                return httpx.Response(200, json={"value": [{"id": "tr-late"}]})
            if path == "/v1.0/me/onlineMeetings/online-1/transcripts/tr-late/content":
                return httpx.Response(200, text=ATTRIBUTED_VTT)
            return httpx.Response(404)

        harness = make_capture_harness(handler)
        try:
            meeting_id = seed_capture_meeting(harness)
            now = datetime.now(timezone.utc)
            with harness.factory() as db:
                meeting = db.get(Meeting, meeting_id)
                async def first():
                    async with self._client(handler) as client:
                        return await attempt_capture(db, harness.settings, meeting, client, now)
                self.assertEqual(asyncio.run(first()), "awaiting")
                self.assertEqual(meeting.status, "AWAITING_TRANSCRIPT")
                self.assertEqual(meeting.capture_attempts, 1)
                self.assertEqual(meeting.next_poll_at, now + timedelta(seconds=5))

                later = now + timedelta(seconds=6)
                async def second():
                    async with self._client(handler) as client:
                        return await attempt_capture(db, harness.settings, meeting, client, later)
                self.assertEqual(asyncio.run(second()), "ready")
                async def third():
                    async with self._client(handler) as client:
                        return await attempt_capture(db, harness.settings, meeting, client, later)
                self.assertEqual(asyncio.run(third()), "skipped")
            self.assertEqual(calls["transcripts"], 2)
            with harness.factory() as db:
                self.assertEqual(len(db.execute(select(Transcript)).scalars().all()), 1)
                self.assertEqual(len(db.execute(select(TranscriptSegment)).scalars().all()), 2)
        finally:
            harness.close()

    def test_consent_gate_and_meeting_end_and_window_boundaries(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise AssertionError(f"Unexpected Graph request: {request.url}")

        harness = make_capture_harness(handler)
        try:
            no_consent_id = seed_capture_meeting(harness, consent=False)
            future_id = seed_capture_meeting(harness, calendar_event_id="evt-future", end_at=datetime.now(timezone.utc) + timedelta(minutes=30))
            expired_id = seed_capture_meeting(
                harness,
                calendar_event_id="evt-expired",
                end_at=datetime.now(timezone.utc) - timedelta(hours=72),
            )
            with harness.factory() as db:
                now = datetime.now(timezone.utc)
                async def run():
                    async with self._client(handler) as client:
                        return [
                            await attempt_capture(db, harness.settings, db.get(Meeting, no_consent_id), client, now),
                            await attempt_capture(db, harness.settings, db.get(Meeting, future_id), client, now),
                            await attempt_capture(db, harness.settings, db.get(Meeting, expired_id), client, now),
                        ]
                self.assertEqual(asyncio.run(run()), ["blocked", "skipped", "failed"])
            with harness.factory() as db:
                self.assertEqual(db.get(Meeting, no_consent_id).blocked_code, "CONSENT_REQUIRED")
                self.assertEqual(db.get(Meeting, future_id).status, "ELIGIBILITY_CHECK")
                self.assertEqual(db.get(Meeting, expired_id).blocked_code, "CAPTURE_WINDOW_EXPIRED")
        finally:
            harness.close()

    def test_run_capture_tick_processes_due_meetings(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts":
                return httpx.Response(200, json={"value": []})
            return httpx.Response(404)

        harness = make_capture_harness(handler)
        try:
            seed_capture_meeting(harness)
            with harness.factory() as db:
                async def run():
                    async with self._client(handler) as client:
                        return await run_capture_tick(db, harness.settings, client)
                result = asyncio.run(run())
            self.assertEqual(result["processed"], 1)
            self.assertEqual(result["awaiting"], 1)
        finally:
            harness.close()


if __name__ == "__main__":
    unittest.main()
