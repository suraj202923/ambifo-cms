import unittest

import httpx
from sqlalchemy import select

from app.models import AuditEvent, Meeting

from .phase5_helpers import ATTRIBUTED_VTT, make_capture_harness, seed_capture_meeting


class MeetingsApiTests(unittest.TestCase):
    def test_consent_capture_detail_transcript_and_retry(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if path == "/v1.0/me/onlineMeetings/online-1/transcripts":
                return httpx.Response(200, json={"value": [{"id": "tr-api"}]})
            if path == "/v1.0/me/onlineMeetings/online-1/transcripts/tr-api/content":
                return httpx.Response(200, text=ATTRIBUTED_VTT)
            return httpx.Response(404)

        harness = make_capture_harness(handler)
        try:
            meeting_id = seed_capture_meeting(harness, consent=False)
            user_headers = harness.headers()

            rejected = harness.client.post(
                f"/api/v1/meetings/{meeting_id}/consent",
                json={"acknowledged": False},
                headers=user_headers,
            )
            self.assertEqual(rejected.status_code, 400)
            self.assertEqual(rejected.json()["error"]["code"], "INVALID_INPUT")

            consent = harness.client.post(
                f"/api/v1/meetings/{meeting_id}/consent",
                json={"acknowledged": True},
                headers=user_headers,
            )
            self.assertEqual(consent.status_code, 200)
            self.assertTrue(consent.json()["consent_acknowledged"])

            captured = harness.client.post(
                f"/api/v1/meetings/{meeting_id}/capture",
                headers=user_headers,
            )
            self.assertEqual(captured.status_code, 200)
            self.assertEqual(captured.json(), {"outcome": "ready", "status": "TRANSCRIPT_READY", "blocked_code": None})

            rows = harness.client.get("/api/v1/meetings", headers=user_headers).json()
            self.assertEqual(len(rows), 1)
            self.assertTrue(rows[0]["consent_acknowledged"])
            self.assertTrue(rows[0]["transcript_ready"])
            self.assertTrue(rows[0]["speaker_attributed"])

            detail = harness.client.get(f"/api/v1/meetings/{meeting_id}", headers=user_headers)
            self.assertEqual(detail.status_code, 200)
            self.assertEqual(detail.json()["transcript"]["content_format"], "text/vtt")
            self.assertEqual(len(detail.json()["participants"]), 0)

            transcript = harness.client.get(f"/api/v1/meetings/{meeting_id}/transcript", headers=user_headers)
            self.assertEqual(transcript.status_code, 200)
            self.assertEqual(transcript.json()["speaker_attributed"], True)
            self.assertEqual(transcript.json()["segments"][0]["speaker_label"], "Alice Smith")
            self.assertEqual(transcript.json()["segments"][0]["start_ms"], 1000)

            invalid_retry = harness.client.post(f"/api/v1/meetings/{meeting_id}/retry", headers=user_headers)
            self.assertEqual(invalid_retry.status_code, 409)

            with harness.factory() as db:
                meeting = db.get(Meeting, meeting_id)
                meeting.status = "CAPTURE_BLOCKED"
                meeting.blocked_code = "GraphAccessToTranscriptsDisabled"
                db.commit()
            retry = harness.client.post(f"/api/v1/meetings/{meeting_id}/retry", headers=user_headers)
            self.assertEqual(retry.status_code, 200)
            self.assertEqual(retry.json()["status"], "ELIGIBILITY_CHECK")
            with harness.factory() as db:
                denied = db.execute(select(AuditEvent).where(AuditEvent.action == "consent_acknowledged")).all()
                self.assertEqual(len(denied), 1)
        finally:
            harness.close()

    def test_authorization_isolation_and_admin_access(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts":
                return httpx.Response(200, json={"value": [{"id": "tr-isolated"}]})
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts/tr-isolated/content":
                return httpx.Response(200, text=ATTRIBUTED_VTT)
            return httpx.Response(404)

        harness = make_capture_harness(handler)
        try:
            meeting_id = seed_capture_meeting(harness)
            other_headers = harness.headers(crm_user_id=2)
            admin_headers = harness.headers(crm_user_id=9, is_admin=True)

            self.assertEqual(harness.client.get("/api/v1/meetings", headers=other_headers).json(), [])
            denied = harness.client.get(f"/api/v1/meetings/{meeting_id}/transcript", headers=other_headers)
            self.assertEqual(denied.status_code, 403)
            self.assertEqual(denied.json()["error"]["code"], "FORBIDDEN")

            with harness.factory() as db:
                audit = db.execute(
                    select(AuditEvent).where(AuditEvent.action == "meeting_access_denied")
                ).scalar_one()
                self.assertIsNotNone(audit.entity_id)

            captured = harness.client.post(f"/api/v1/meetings/{meeting_id}/capture", headers=admin_headers)
            self.assertEqual(captured.status_code, 200)
            self.assertEqual(captured.json()["outcome"], "ready")
            detail = harness.client.get(f"/api/v1/meetings/{meeting_id}", headers=admin_headers)
            self.assertEqual(detail.status_code, 200)
            transcript = harness.client.get(f"/api/v1/meetings/{meeting_id}/transcript", headers=admin_headers)
            self.assertEqual(transcript.status_code, 200)
        finally:
            harness.close()

    def test_ui_includes_explicit_capture_notice(self) -> None:
        harness = make_capture_harness(lambda request: httpx.Response(404))
        try:
            ui = harness.client.get("/ui/connection")
            self.assertEqual(ui.status_code, 200)
            self.assertIn("Capture notice", ui.text)
            self.assertIn("No hidden recording", ui.text)
            self.assertIn("Acknowledge notice", ui.text)
        finally:
            harness.close()


if __name__ == "__main__":
    unittest.main()
