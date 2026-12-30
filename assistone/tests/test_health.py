import unittest

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import build_engine, build_session_factory, get_db
from app.main import create_app
from tests.helpers import make_settings


class HealthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = make_settings()
        self.engine = build_engine(self.settings)
        self.factory = build_session_factory(self.engine)
        self.app = create_app(self.settings)

        def override_db():
            db: Session = self.factory()
            try:
                yield db
            finally:
                db.close()

        self.app.dependency_overrides[get_db] = override_db
        self.app.dependency_overrides[get_settings] = lambda: self.settings
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_liveness(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"status": "ok", "service": "assistone"})
        self.assertTrue(res.headers.get("X-Trace-Id"))

    def test_readiness(self) -> None:
        with self.engine.begin() as conn:
            conn.execute(text("SELECT 1"))
        res = self.client.get("/ready")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["environment"], "local")
