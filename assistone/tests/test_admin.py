import unittest
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import Settings, get_settings
from app.database import Base, get_db
from app.errors import register_exception_handlers
from app.models import Meeting, UsersRef
from app.routers import admin
from app.security.service_auth import sign_service_jwt


class AdminTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine)
        self.settings = Settings(_env_file=None)
        app = FastAPI()
        register_exception_handlers(app)
        app.include_router(admin.router)

        def override_db():
            db = self.factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_settings] = lambda: self.settings
        self.client = TestClient(app, raise_server_exceptions=False)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def headers(self, *, is_admin=True):
        token = sign_service_jwt({"crm_user_id": 1, "email": "owner@ambifo.com", "is_admin": is_admin, "assignee_customer_ids": []}, self.settings.service_signing_key.get_secret_value())
        return {"Authorization": f"Bearer {token}"}

    def test_metrics_and_audits_require_admin(self):
        self.assertEqual(self.client.get("/api/v1/admin/metrics", headers=self.headers(is_admin=False)).status_code, 403)
        ok = self.client.get("/api/v1/admin/metrics", headers=self.headers(is_admin=True))
        self.assertEqual(ok.status_code, 200)
        self.assertIn("meetings_total", ok.json())
        denied = self.client.get("/api/v1/admin/audits", headers=self.headers(is_admin=False))
        self.assertEqual(denied.status_code, 403)

    def test_retention_purge_admin_only(self):
        with self.factory() as db:
            user = UsersRef(crm_user_id=1, email="owner@ambifo.com", is_admin=True)
            db.add(user)
            db.flush()
            now = datetime.now(timezone.utc)
            db.add(Meeting(user_ref_id=user.id, calendar_event_id="old", subject="old", start_at=now - timedelta(days=500), end_at=now - timedelta(days=499), status="APPROVED"))
            db.commit()
        denied = self.client.post("/api/v1/admin/retention/purge", headers=self.headers(is_admin=False))
        self.assertEqual(denied.status_code, 403)
        ok = self.client.post("/api/v1/admin/retention/purge", headers=self.headers(is_admin=True))
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["deleted_meetings"], 1)
        audits = self.client.get("/api/v1/admin/audits", headers=self.headers(is_admin=True))
        self.assertEqual(audits.status_code, 200)
        self.assertTrue(any(row["action"] == "meeting_retention_purged" for row in audits.json()))


if __name__ == "__main__":
    unittest.main()
