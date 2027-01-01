import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import Settings, get_settings
from app.database import Base, get_db
from app.errors import register_exception_handlers
from app.models import AuditEvent, UsersRef
from app.routers import admin
from app.security.service_auth import sign_service_jwt
from scripts import backup_restore_drill, load_test

ROOT = Path(__file__).resolve().parents[1]


class Phase9OperationsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.db"
        self.engine = create_engine(f"sqlite+pysqlite:///{self.db_path}", connect_args={"check_same_thread": False})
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
        self.tmp.cleanup()

    def headers(self, *, is_admin=True):
        token = sign_service_jwt(
            {"crm_user_id": 1, "email": "owner@ambifo.com", "is_admin": is_admin, "assignee_customer_ids": []},
            self.settings.service_signing_key.get_secret_value(),
        )
        return {"Authorization": f"Bearer {token}"}

    def test_prometheus_metrics_require_admin_and_expose_expected_series(self):
        denied = self.client.get("/api/v1/admin/metrics/prometheus", headers=self.headers(is_admin=False))
        self.assertEqual(denied.status_code, 403)
        with closing(self.factory()) as db:
            user = UsersRef(crm_user_id=1, email="owner@ambifo.com", is_admin=True)
            db.add(user)
            db.flush()
            db.add(
                AuditEvent(
                    actor_user_ref_id=user.id,
                    entity_type="meeting",
                    entity_id=user.id,
                    action="capture_blocked",
                    metadata_json={"inner_code": "GraphAccessToTranscriptsDisabled"},
                    occurred_at=datetime.now(timezone.utc) - timedelta(minutes=2),
                )
            )
            db.commit()
        ok = self.client.get("/api/v1/admin/metrics/prometheus", headers=self.headers(is_admin=True))
        self.assertEqual(ok.status_code, 200)
        self.assertIn("text/plain", ok.headers["content-type"])
        body = ok.text
        self.assertIn("assistone_meetings_total 0", body)
        self.assertIn("assistone_capture_blocked_recent 1", body)
        self.assertIn('assistone_info{environment="local"} 1', body)
        self.assertNotIn("replace-with-at-least", body)

    def test_cloudwatch_alarm_templates_are_valid(self):
        alarms = json.loads((ROOT / "deploy" / "cloudwatch-alarms.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(alarms), 5)
        names = [alarm["AlarmName"] for alarm in alarms]
        self.assertIn("AssistOneSyncQueueFailed", names)
        self.assertIn("AssistOneCaptureBlockedSpike", names)
        for alarm in alarms:
            self.assertIn("Threshold", alarm)
            self.assertIn("AlarmActions", alarm)

    def test_load_test_summary_and_percentiles(self):
        self.assertEqual(load_test.percentile([], 95), 0.0)
        self.assertAlmostEqual(load_test.percentile([0.1, 0.2, 0.3, 0.4], 50), 0.25)
        report = load_test.summarize([(200, 0.01, ""), (200, 0.03, ""), (500, 0.05, "HTTP 500")])
        self.assertEqual(report["requests"], 3)
        self.assertEqual(report["errors"], 1)
        self.assertEqual(report["error_rate"], 0.3333)
        self.assertEqual(report["status_codes"]["200"], 2)

    def test_load_test_signed_headers_are_valid(self):
        headers = load_test.signed_headers(self.settings.service_signing_key.get_secret_value(), 1, "owner@ambifo.com", True)
        self.assertTrue(headers["Authorization"].startswith("Bearer "))

    def test_sqlite_backup_restore_drill_verifies_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "assistone.sqlite"
            with closing(sqlite3.connect(db_path)) as conn:
                conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY)")
                conn.execute("INSERT INTO sample (id) VALUES (1)")
                conn.commit()
            report = backup_restore_drill.run_sqlite_drill(db_path)
        self.assertEqual(report["integrity"], "ok")
        self.assertTrue(report["match"])
        self.assertEqual(report["restored_counts"]["sample"], 1)


if __name__ == "__main__":
    unittest.main()
