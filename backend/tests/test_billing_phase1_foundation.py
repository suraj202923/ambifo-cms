from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_TMP_DB = tempfile.NamedTemporaryFile(prefix="billing_phase1_", suffix=".db", delete=False)
_TMP_DB.close()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_DB.name.replace(chr(92), '/')}")
os.environ.setdefault("SECRET_KEY", "test-secret")
os.environ.setdefault("DEFAULT_ADMIN_USERNAME", "admin")
os.environ.setdefault("DEFAULT_ADMIN_PASSWORD", "admin123")

from app.database import Base, get_db  # noqa: E402
from app.deps import get_current_user, require_admin  # noqa: E402
from app.models.user import User  # noqa: E402
from app.routers import billing, billing_v1  # noqa: E402
from app.services.settings import set_setting  # noqa: E402


class BillingPhase1FoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            os.environ["DATABASE_URL"],
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        Base.metadata.create_all(bind=cls.engine)

        db = cls.SessionLocal()
        admin = User(username="admin", email="admin@example.com", password_hash="x", is_active=True, is_admin=True)
        finance = User(username="finance", email="finance@example.com", password_hash="x", is_active=True, is_admin=False)
        sales = User(username="sales", email="sales@example.com", password_hash="x", is_active=True, is_admin=False)
        db.add_all([admin, finance, sales])
        db.commit()
        db.refresh(admin); db.refresh(finance); db.refresh(sales)
        set_setting(db, f"user.{finance.id}.billing_role", "finance")
        set_setting(db, f"user.{sales.id}.billing_role", "sales")
        cls.admin = SimpleNamespace(id=admin.id, username=admin.username, email=admin.email, is_active=True, is_admin=True)
        cls.finance = SimpleNamespace(id=finance.id, username=finance.username, email=finance.email, is_active=True, is_admin=False)
        cls.sales = SimpleNamespace(id=sales.id, username=sales.username, email=sales.email, is_active=True, is_admin=False)
        db.close()

        app = FastAPI()
        app.include_router(billing.router)
        app.include_router(billing_v1.router)
        cls.app = app

        def override_get_db():
            db = cls.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db

        cls.db = cls.SessionLocal()
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls.client.close()
        cls.engine.dispose()
        try:
            os.unlink(_TMP_DB.name)
        except FileNotFoundError:
            pass

    def _as(self, user):
        self.app.dependency_overrides[get_current_user] = lambda: user
        self.app.dependency_overrides[require_admin] = lambda: user
        return self.client

    def test_access_endpoint_reports_role(self):
        c = self._as(self.sales)
        r = c.get("/api/v1/billing/me/access")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["billing_role"], "sales")

    def test_company_settings_read_and_update_permissions(self):
        c = self._as(self.sales)
        r = c.get("/api/v1/billing/settings/company")
        self.assertEqual(r.status_code, 200, r.text)
        r = c.put("/api/v1/billing/settings/company", json={"company_name": "Nope"})
        self.assertEqual(r.status_code, 403)

        c = self._as(self.finance)
        r = c.put("/api/v1/billing/settings/company", json={"company_name": "Ambifo Test", "default_currency": "INR"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["company_name"], "Ambifo Test")

    def test_currency_and_exchange_rate_foundation(self):
        c = self._as(self.finance)
        r = c.post("/api/v1/billing/currencies", json={"code": "USD", "name": "US Dollar", "symbol": "$", "precision": 2, "is_active": True})
        self.assertIn(r.status_code, (200, 201, 409), r.text)
        r = c.get("/api/v1/billing/currencies")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(any(x["code"] == "USD" for x in r.json()))

        r = c.post("/api/v1/billing/exchange-rates", json={"base_currency": "USD", "quote_currency": "INR", "rate": "83.1", "effective_at": "2026-01-02", "source": "manual", "is_active": True})
        self.assertEqual(r.status_code, 201, r.text)
        r = c.get("/api/v1/billing/exchange-rates?base_currency=USD&quote_currency=INR")
        self.assertEqual(r.status_code, 200)
        self.assertGreaterEqual(len(r.json()), 1)

    def test_legacy_billing_write_requires_finance_or_admin(self):
        c = self._as(self.sales)
        r = c.get("/api/billing/stats")
        self.assertEqual(r.status_code, 200, r.text)
        r = c.post("/api/billing/services", json={"name": "Managed Service", "unit_price": 10, "billing_interval": "monthly", "is_active": True})
        self.assertEqual(r.status_code, 403, r.text)

        c = self._as(self.finance)
        r = c.post("/api/billing/services", json={"name": "Managed Service", "unit_price": 10, "billing_interval": "monthly", "is_active": True})
        self.assertEqual(r.status_code, 201, r.text)


if __name__ == "__main__":
    unittest.main()
