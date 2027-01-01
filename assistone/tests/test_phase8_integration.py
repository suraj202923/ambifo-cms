import unittest
from unittest.mock import patch
from uuid import UUID

import httpx
from pydantic import SecretStr
from sqlalchemy import select

from app.models import AuditEvent, CrmMeetingLink, CrmSyncQueue, UsersRef
from app.security.service_auth import sign_service_jwt
from tests.phase5_helpers import make_capture_harness, seed_capture_meeting
from tests.test_summaries import VTT_WITH_ACTION


class Phase8IntegrationTests(unittest.TestCase):
    def _harness(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts":
                return httpx.Response(200, json={"value": [{"id": "tr-summary"}]})
            if request.url.path == "/v1.0/me/onlineMeetings/online-1/transcripts/tr-summary/content":
                return httpx.Response(200, text=VTT_WITH_ACTION)
            return httpx.Response(404)

        return make_capture_harness(handler)

    def _captured(self, harness):
        meeting_id = str(seed_capture_meeting(harness))
        headers = harness.headers()
        self.assertEqual(harness.client.post(f"/api/v1/meetings/{meeting_id}/capture", headers=headers).status_code, 200)
        self.assertEqual(
            harness.client.post(f"/api/v1/meetings/{meeting_id}/summary/generate", json={}, headers=headers).status_code,
            200,
        )
        return meeting_id

    def _crm_headers(self, harness, *, crm_user_id=1, email="owner@ambifo.com", is_admin=True, assignees=()):
        token = sign_service_jwt(
            {
                "crm_user_id": crm_user_id,
                "email": email,
                "is_admin": is_admin,
                "assignee_customer_ids": list(assignees),
            },
            harness.settings.service_signing_key.get_secret_value(),
        )
        return {"Authorization": f"Bearer {token}"}

    def test_approval_enqueues_and_delivers_to_crm_idempotently(self):
        harness = self._harness()
        try:
            meeting_id = self._captured(harness)
            with harness.factory() as db:
                db.add(CrmMeetingLink(meeting_id=UUID(meeting_id), crm_customer_id=1042, match_method="exact_email"))
                db.commit()
            harness.settings.crm_service_url = "http://crm.example.test"
            harness.settings.crm_service_signing_key = SecretStr("k" * 48)
            versions = harness.client.get(f"/api/v1/meetings/{meeting_id}/summaries", headers=harness.headers()).json()
            v1 = versions[0]
            action_ids = [item["id"] for item in v1["action_items"]]
            captured = {}

            def crm_handler(url: str, *, json: dict, headers: dict, timeout: float) -> httpx.Response:
                captured["url"] = url
                captured["auth"] = headers.get("Authorization")
                captured["body"] = httpx.Request("POST", url, json=json).content.decode("utf-8")
                body = json
                return httpx.Response(
                    200,
                    json={
                        "crm_customer_id": body["crm_customer_id"],
                        "summary_recorded": True,
                        "results": {
                            item["idempotency_key"]: {"task_id": idx + 100, "created": True}
                            for idx, item in enumerate(body["action_items"])
                        },
                    },
                )

            with patch("app.services.crm_sync.httpx.post", side_effect=crm_handler):
                approved = harness.client.post(
                    f"/api/v1/meetings/{meeting_id}/approval",
                    json={
                        "summary_version_id": v1["id"],
                        "decision": "approve",
                        "approved_action_item_ids": action_ids,
                        "sync_to_crm": True,
                    },
                    headers=harness.headers(),
                )
            self.assertEqual(approved.status_code, 200)
            self.assertIsNotNone(approved.json()["crm_sync_queue_id"])
            self.assertEqual(captured["url"], "http://crm.example.test/api/integrations/assistone/sync")
            self.assertTrue(captured["auth"].startswith("Bearer "))
            self.assertIn('"crm_customer_id":1042', captured["body"])
            with harness.factory() as db:
                rows = db.execute(select(CrmSyncQueue)).scalars().all()
                self.assertEqual(len(rows), len(action_ids))
                self.assertTrue(all(row.status == "synced" and row.remote_task_id for row in rows))
                audits = db.execute(select(AuditEvent)).scalars().all()
                actions = {a.action for a in audits}
                self.assertIn("crm_sync_enqueued", actions)
                self.assertIn("crm_sync_delivered", actions)
                approval_audit = next(a for a in audits if a.action == "summary_approved")
                self.assertTrue(approval_audit.metadata_json["crm_sync_enqueued"])

            duplicate = harness.client.post(
                f"/api/v1/meetings/{meeting_id}/approval",
                json={"summary_version_id": v1["id"], "decision": "approve"},
                headers=harness.headers(),
            )
            self.assertEqual(duplicate.status_code, 409)
        finally:
            harness.close()

    def test_crm_integration_endpoints_scope_access(self):
        harness = self._harness()
        try:
            meeting_id = self._captured(harness)
            with harness.factory() as db:
                db.add(CrmMeetingLink(meeting_id=UUID(meeting_id), crm_customer_id=1042, match_method="manual"))
                db.commit()
            versions = harness.client.get(f"/api/v1/meetings/{meeting_id}/summaries", headers=harness.headers()).json()
            v1 = versions[0]
            approved = harness.client.post(
                f"/api/v1/meetings/{meeting_id}/approval",
                json={
                    "summary_version_id": v1["id"],
                    "decision": "approve",
                    "approved_action_item_ids": [v1["action_items"][0]["id"]],
                },
                headers=harness.headers(),
            )
            self.assertEqual(approved.status_code, 200)

            admin = self._crm_headers(harness, is_admin=True)
            meetings = harness.client.get("/api/v1/integrations/crm/customers/1042/meetings", headers=admin)
            self.assertEqual(meetings.status_code, 200)
            self.assertEqual(len(meetings.json()["meetings"]), 1)
            self.assertEqual(meetings.json()["meetings"][0]["approved_summary"]["status"], "approved")

            detail = harness.client.get(f"/api/v1/integrations/crm/meetings/{meeting_id}/approved", headers=admin)
            self.assertEqual(detail.status_code, 200)
            self.assertEqual(len(detail.json()["action_items"]), 1)
            self.assertEqual(detail.json()["action_items"][0]["approval_status"], "approved")

            denied = self._crm_headers(harness, crm_user_id=2, email="other@ambifo.com", is_admin=False)
            self.assertEqual(
                harness.client.get("/api/v1/integrations/crm/customers/1042/meetings", headers=denied).status_code,
                403,
            )
            self.assertEqual(
                harness.client.get(f"/api/v1/integrations/crm/meetings/{meeting_id}/approved", headers=denied).status_code,
                403,
            )
            scoped = self._crm_headers(
                harness, crm_user_id=2, email="other@ambifo.com", is_admin=False, assignees=[1042]
            )
            self.assertEqual(
                harness.client.get("/api/v1/integrations/crm/customers/1042/meetings", headers=scoped).status_code,
                200,
            )
        finally:
            harness.close()

    def test_crm_connect_stores_user_reference(self):
        harness = self._harness()
        try:
            resp = harness.client.post(
                "/api/v1/integrations/crm/connect",
                json={"crm_user_id": 9, "email": "owner@ambifo.com", "consent_status": "delegated"},
                headers=self._crm_headers(harness, is_admin=True),
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json()["crm_user_id"], 9)
            with harness.factory() as db:
                user = db.execute(select(UsersRef).where(UsersRef.email == "owner@ambifo.com")).scalar_one()
                self.assertEqual(user.crm_user_id, 9)
        finally:
            harness.close()

    def test_manual_crm_link_and_delete_meeting(self):
        harness = self._harness()
        try:
            meeting_id = self._captured(harness)
            owner = harness.headers(assignee_customer_ids=[1042])
            other = harness.headers(crm_user_id=2, email="other@ambifo.com", is_admin=False, assignee_customer_ids=[999])

            denied = harness.client.post(
                f"/api/v1/meetings/{meeting_id}/crm-link",
                json={"crm_customer_id": 1042},
                headers=other,
            )
            self.assertEqual(denied.status_code, 403)

            linked = harness.client.post(
                f"/api/v1/meetings/{meeting_id}/crm-link",
                json={"crm_customer_id": 1042},
                headers=owner,
            )
            self.assertEqual(linked.status_code, 200)
            self.assertEqual(linked.json()["crm_customer_id"], 1042)

            denied_delete = harness.client.delete(f"/api/v1/meetings/{meeting_id}", headers=other)
            self.assertEqual(denied_delete.status_code, 403)

            deleted = harness.client.delete(f"/api/v1/meetings/{meeting_id}", headers=owner)
            self.assertEqual(deleted.status_code, 204)
            self.assertEqual(harness.client.get(f"/api/v1/meetings/{meeting_id}", headers=owner).status_code, 404)
            with harness.factory() as db:
                audits = db.execute(select(AuditEvent).where(AuditEvent.action == "meeting_deleted")).scalars().all()
                self.assertEqual(len(audits), 1)
        finally:
            harness.close()
