import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import Settings, get_settings
from app.database import Base, get_db
from app.models import CrmTask, Customer, OpportunityHistory, User
from app.routers.assistone_integration import router
from app.security import create_access_token
from app.services.assistone_auth import sign_service_jwt


class AssistOneCrmIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.settings = Settings(
            _env_file=None,
            assistone_api_url="http://assistone.example.test",
            assistone_api_signing_key="A" * 48,
            assistone_service_signing_key="S" * 48,
        )
        app = FastAPI()
        app.include_router(router)

        def override_db():
            db = self.factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_settings] = lambda: self.settings
        self.client = TestClient(app)
        with self.factory() as db:
            admin = User(username="admin", email="admin@ambifo.com", password_hash="x", is_active=True, is_admin=True)
            owner = User(username="owner", email="owner@ambifo.com", password_hash="x", is_active=True, is_admin=False)
            other = User(username="other", email="other@ambifo.com", password_hash="x", is_active=True, is_admin=False)
            db.add_all([admin, owner, other])
            db.flush()
            customer = Customer(
                customer_name="Acme",
                email="acme@example.com",
                assign_to_user_id=owner.id,
            )
            db.add(customer)
            db.commit()
            self.admin_id = admin.id
            self.owner_id = owner.id
            self.other_id = other.id
            self.customer_id = customer.id

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def user_headers(self, username: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token(username)}"}

    def service_headers(self, *, crm_user_id: int, email: str, is_admin: bool, assignees=(), key=None):
        token = sign_service_jwt(
            {
                "crm_user_id": crm_user_id,
                "email": email,
                "is_admin": is_admin,
                "assignee_customer_ids": list(assignees),
            },
            key or self.settings.assistone_service_signing_key,
            audience="ambifo-crm",
            issuer="assistone",
        )
        return {"Authorization": f"Bearer {token}"}

    def test_sync_is_idempotent_and_writes_summary_history(self):
        payload = {
            "source_meeting_id": "meeting-1",
            "summary_version_id": "version-1",
            "crm_customer_id": self.customer_id,
            "approved_by": self.owner_id,
            "summary_text": "Approved meeting summary text",
            "action_items": [
                {
                    "idempotency_key": "action_item:11111111-1111-4111-8111-111111111111",
                    "title": "Send proposal",
                    "due_at": "2026-12-30T17:00:00+00:00",
                }
            ],
        }
        headers = self.service_headers(crm_user_id=self.owner_id, email="owner@ambifo.com", is_admin=False)
        first = self.client.post("/api/integrations/assistone/sync", json=payload, headers=headers)
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.json()["summary_recorded"])
        key = payload["action_items"][0]["idempotency_key"]
        self.assertTrue(first.json()["results"][key]["created"])

        second = self.client.post("/api/integrations/assistone/sync", json=payload, headers=headers)
        self.assertEqual(second.status_code, 200)
        self.assertFalse(second.json()["results"][key]["created"])
        self.assertEqual(
            first.json()["results"][key]["task_id"],
            second.json()["results"][key]["task_id"],
        )
        with self.factory() as db:
            self.assertEqual(db.query(CrmTask).count(), 1)
            histories = db.query(OpportunityHistory).filter(OpportunityHistory.customer_id == self.customer_id).all()
            self.assertEqual(len(histories), 1)
            self.assertTrue(histories[0].changes_summary.startswith("[AssistOne version-1] "))

    def test_sync_rejects_bad_token_and_unauthorized_approver(self):
        payload = {
            "crm_customer_id": self.customer_id,
            "approved_by": self.other_id,
            "action_items": [{"idempotency_key": "action_item:22222222-2222-4222-8222-222222222222", "title": "Task"}],
        }
        self.assertEqual(self.client.post("/api/integrations/assistone/sync", json=payload).status_code, 401)
        wrong_key = self.service_headers(
            crm_user_id=self.other_id, email="other@ambifo.com", is_admin=False, key="X" * 48
        )
        self.assertEqual(self.client.post("/api/integrations/assistone/sync", json=payload, headers=wrong_key).status_code, 401)
        other_token = self.service_headers(crm_user_id=self.other_id, email="other@ambifo.com", is_admin=False)
        self.assertEqual(
            self.client.post("/api/integrations/assistone/sync", json=payload, headers=other_token).status_code, 403
        )
        mismatch = self.service_headers(crm_user_id=self.owner_id, email="owner@ambifo.com", is_admin=False)
        self.assertEqual(
            self.client.post("/api/integrations/assistone/sync", json=payload, headers=mismatch).status_code, 403
        )

    def test_manual_task_and_list_customer_tasks(self):
        headers = self.user_headers("owner")
        created = self.client.post(
            f"/api/customers/{self.customer_id}/tasks",
            json={"title": "Call customer", "due_at": "2026-12-30T17:00:00Z"},
            headers=headers,
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["source"], "manual")
        listed = self.client.get(f"/api/customers/{self.customer_id}/tasks", headers=headers)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.json()), 1)
        denied = self.client.get(f"/api/customers/{self.customer_id}/tasks", headers=self.user_headers("other"))
        self.assertEqual(denied.status_code, 403)

    def test_customer_assistone_meetings_proxies_with_service_token(self):
        captured = {}

        def fake_request(method, url, *, headers, json=None, timeout):
            captured["method"] = method
            captured["url"] = url
            captured["headers"] = headers
            return type("R", (), {"status_code": 200, "json": lambda self: {"meetings": []}})()

        with patch("app.routers.assistone_integration.httpx.request", side_effect=fake_request):
            resp = self.client.get(
                f"/api/customers/{self.customer_id}/assistone/meetings",
                headers=self.user_headers("owner"),
            )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["meetings"], [])
        self.assertEqual(resp.json()["customer"]["customer_name"], "Acme")
        self.assertEqual(captured["method"], "GET")
        self.assertEqual(
            captured["url"],
            f"http://assistone.example.test/api/v1/integrations/crm/customers/{self.customer_id}/meetings",
        )
        self.assertTrue(captured["headers"]["Authorization"].startswith("Bearer "))
        with self.factory() as db:
            histories = db.query(OpportunityHistory).filter(
                OpportunityHistory.customer_id == self.customer_id,
                OpportunityHistory.action == "assistone_meetings_viewed",
            ).all()
            self.assertEqual(len(histories), 1)

    def test_link_assistone_meeting_proxies_and_audits(self):
        captured = {}
        customer_id = self.customer_id

        def fake_request(method, url, *, headers, json=None, timeout):
            captured["method"] = method
            captured["url"] = url
            captured["json"] = json
            return type("R", (), {"status_code": 200, "json": lambda self: {"meeting_id": "m1", "crm_customer_id": customer_id}})()

        with patch("app.routers.assistone_integration.httpx.request", side_effect=fake_request):
            resp = self.client.post(
                "/api/assistone/meetings/m1/crm-link",
                json={"crm_customer_id": customer_id},
                headers=self.user_headers("owner"),
            )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(captured["method"], "POST")
        self.assertEqual(captured["json"]["crm_customer_id"], self.customer_id)
        self.assertEqual(captured["json"]["crm_contact_email"], "acme@example.com")
        self.assertEqual(captured["json"]["crm_account_name"], "Acme")
        with self.factory() as db:
            histories = db.query(OpportunityHistory).filter(
                OpportunityHistory.customer_id == self.customer_id,
                OpportunityHistory.action == "assistone_meeting_linked",
            ).all()
            self.assertEqual(len(histories), 1)

    def test_status_reports_configuration(self):
        resp = self.client.get("/api/assistone/status", headers=self.user_headers("owner"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["configured"])
        self.assertTrue(data["api_url_set"])
        self.assertTrue(data["signing_key_set"])

    def test_list_assistone_meetings_proxies_user_scoped(self):
        captured = {}

        def fake_get(url, *, headers, params, timeout):
            captured["url"] = url
            captured["headers"] = headers
            captured["params"] = params
            return type("R", (), {"status_code": 200, "json": lambda self: [{"id": "m1", "subject": "Demo"}]})()

        with patch("app.routers.assistone_integration.httpx.get", side_effect=fake_get):
            resp = self.client.get("/api/assistone/meetings?status=APPROVED", headers=self.user_headers("owner"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()[0]["id"], "m1")
        self.assertEqual(captured["url"], "http://assistone.example.test/api/v1/meetings")
        self.assertEqual(captured["params"], {"status": "APPROVED"})
        self.assertTrue(captured["headers"]["Authorization"].startswith("Bearer "))

    def test_connect_and_approved_summary_proxy(self):
        captured = {}

        def fake_post(url, *, headers, json, timeout):
            captured["connect_url"] = url
            captured["connect_json"] = json
            return type("R", (), {"status_code": 200, "json": lambda self: {"user_ref_id": "u1", "crm_user_id": 1, "consent_status": "delegated"}})()

        with patch("app.routers.assistone_integration.httpx.post", side_effect=fake_post):
            resp = self.client.post("/api/assistone/connect", headers=self.user_headers("owner"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(captured["connect_json"]["crm_user_id"], self.owner_id)

        def fake_request(method, url, *, headers, json=None, timeout):
            captured["method"] = method
            captured["url"] = url
            return type("R", (), {"status_code": 200, "json": lambda self: {"meeting_id": "m1", "version": 1, "summary_text": "ok", "action_items": []}})()

        with patch("app.routers.assistone_integration.httpx.request", side_effect=fake_request):
            resp = self.client.get(f"/api/customers/{self.customer_id}/assistone/meetings/m1/approved", headers=self.user_headers("owner"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["meeting_id"], "m1")
        with self.factory() as db:
            histories = db.query(OpportunityHistory).filter(
                OpportunityHistory.customer_id == self.customer_id,
                OpportunityHistory.action == "assistone_approved_summary_viewed",
            ).all()
            self.assertEqual(len(histories), 1)
