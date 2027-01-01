import unittest
from uuid import UUID

import httpx
from sqlalchemy import select

from app.models import AuditEvent, CrmSyncQueue, Meeting

from .phase5_helpers import make_capture_harness, seed_capture_meeting

VTT_WITH_ACTION = """WEBVTT

00:00:01.000 --> 00:00:04.000
<v Alice Smith>We decided to move forward with the renewal.

00:00:04.500 --> 00:00:09.000
<v Bob Jones>I will send the revised proposal by 2026-12-30 17:00.

00:00:09.500 --> 00:00:12.000
<v Alice Smith>Please review the pricing after that.
"""


class SummaryPhase7Tests(unittest.TestCase):
    def _harness(self, content: str = VTT_WITH_ACTION):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts":
                return httpx.Response(200, json={"value": [{"id": "tr-summary"}]})
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts/tr-summary/content":
                return httpx.Response(200, text=content)
            return httpx.Response(404)
        return make_capture_harness(handler)

    def _captured_meeting(self, harness) -> str:
        meeting_id = str(seed_capture_meeting(harness))
        headers = harness.headers()
        resp = harness.client.post(f"/api/v1/meetings/{meeting_id}/capture", headers=headers)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["outcome"], "ready")
        generated = harness.client.post(f"/api/v1/meetings/{meeting_id}/summary/generate", json={}, headers=headers)
        self.assertEqual(generated.status_code, 200)
        return meeting_id

    def test_capture_creates_reviewable_draft_with_evidence_and_no_hallucinated_owner_date(self) -> None:
        harness = self._harness()
        try:
            meeting_id = self._captured_meeting(harness)
            detail = harness.client.get(f"/api/v1/meetings/{meeting_id}", headers=harness.headers()).json()
            self.assertEqual(detail["status"], "REVIEW_REQUIRED")
            summary = detail["latest_summary"]
            self.assertIsNotNone(summary)
            self.assertEqual(summary["status"], "review_required")
            self.assertEqual(summary["model_ref"], "assistone-local-extractive-v1")
            self.assertTrue(summary["decisions"])
            items = summary["action_items"]
            self.assertTrue(items)
            explicit = [i for i in items if "send the revised proposal" in (i["details"] or "").lower()]
            self.assertTrue(explicit)
            self.assertEqual(explicit[0]["origin"], "explicit")
            self.assertIsNone(explicit[0]["owner_email"])
            self.assertEqual(explicit[0]["due_at"], "2026-12-30T17:00:00+00:00")
            self.assertEqual(explicit[0]["segment_refs"], [2])
            inferred = [i for i in items if "review the pricing" in (i["details"] or "").lower()]
            self.assertTrue(inferred)
            self.assertEqual(inferred[0]["origin"], "inferred")
            self.assertIsNone(inferred[0]["owner_email"])
            self.assertIsNone(inferred[0]["due_at"])
        finally:
            harness.close()

    def test_regenerate_preserves_approved_version_and_approval_requires_no_crm_write(self) -> None:
        harness = self._harness()
        try:
            meeting_id = self._captured_meeting(harness)
            headers = harness.headers()
            versions = harness.client.get(f"/api/v1/meetings/{meeting_id}/summaries", headers=headers).json()
            self.assertEqual(len(versions), 1)
            v1 = versions[0]
            action_id = v1["action_items"][0]["id"]

            approved = harness.client.post(
                f"/api/v1/meetings/{meeting_id}/approval",
                json={
                    "summary_version_id": v1["id"],
                    "decision": "approve",
                    "approved_action_item_ids": [action_id],
                    "sync_to_crm": True,
                },
                headers=headers,
            )
            self.assertEqual(approved.status_code, 200)
            body = approved.json()
            self.assertEqual(body["status"], "approved")
            self.assertIsNone(body["crm_sync_queue_id"])
            self.assertTrue(any(i["approval_status"] == "approved" for i in body["action_items"]))

            edit = harness.client.patch(
                f"/api/v1/meetings/{meeting_id}/summary/{v1['id']}",
                json={"summary_text": "tamper"},
                headers=headers,
            )
            self.assertEqual(edit.status_code, 409)

            regen = harness.client.post(f"/api/v1/meetings/{meeting_id}/summary/regenerate", headers=headers)
            self.assertEqual(regen.status_code, 200)
            v2 = regen.json()
            self.assertEqual(v2["version"], 2)
            self.assertEqual(v2["status"], "review_required")

            versions2 = harness.client.get(f"/api/v1/meetings/{meeting_id}/summaries", headers=headers).json()
            self.assertEqual([v["version"] for v in versions2], [2, 1])
            self.assertEqual(versions2[1]["status"], "approved")
            self.assertEqual(versions2[1]["summary_text"], v1["summary_text"])

            with harness.factory() as db:
                self.assertEqual(db.query(CrmSyncQueue).count(), 0)
                meeting = db.get(Meeting, UUID(meeting_id))
                self.assertEqual(meeting.status, "REVIEW_REQUIRED")
                audits = db.execute(select(AuditEvent).where(AuditEvent.action.in_(["summary_generated", "summary_approved"]))).scalars().all()
                self.assertTrue(any(a.action == "summary_generated" for a in audits))
                self.assertTrue(any(a.action == "summary_approved" and a.metadata_json["crm_sync_enqueued"] is False for a in audits))
        finally:
            harness.close()

    def test_edit_validation_and_access_control(self) -> None:
        harness = self._harness()
        try:
            meeting_id = self._captured_meeting(harness)
            owner = harness.headers()
            other = harness.headers(crm_user_id=2)
            v1 = harness.client.get(f"/api/v1/meetings/{meeting_id}/summaries", headers=owner).json()[0]

            denied = harness.client.post(f"/api/v1/meetings/{meeting_id}/summary/regenerate", headers=other)
            self.assertEqual(denied.status_code, 403)

            bad = harness.client.patch(
                f"/api/v1/meetings/{meeting_id}/summary/{v1['id']}",
                json={"decisions": [{"text": "x", "origin": "explicit", "segment_refs": [999]}]},
                headers=owner,
            )
            self.assertEqual(bad.status_code, 400)
            self.assertEqual(bad.json()["error"]["code"], "INVALID_INPUT")

            bad_owner = harness.client.patch(
                f"/api/v1/meetings/{meeting_id}/summary/{v1['id']}",
                json={"action_items": [{"title": "t", "origin": "explicit", "owner_email": "not-an-email", "segment_refs": [1]}]},
                headers=owner,
            )
            self.assertEqual(bad_owner.status_code, 400)
        finally:
            harness.close()
