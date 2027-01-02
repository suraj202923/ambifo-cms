from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_TMP_DB = tempfile.NamedTemporaryFile(prefix="billing_phase2_", suffix=".db", delete=False)
_TMP_DB.close()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_DB.name.replace(chr(92), '/')}")
os.environ.setdefault("SECRET_KEY", "test-secret")

from app.database import Base, get_db  # noqa: E402
from app.deps import get_current_user  # noqa: E402
from app.models.billing import BillingCustomer  # noqa: E402
from app.models.crm import Customer  # noqa: E402
from app.models.user import User  # noqa: E402
from app.routers import billing_v1  # noqa: E402
from app.services.settings import set_setting  # noqa: E402


class BillingPhase2InvoiceTests(unittest.TestCase):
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
        admin = User(username="p2_admin", email="p2_admin@example.com", password_hash="x", is_active=True, is_admin=True)
        finance = User(username="p2_finance", email="p2_finance@example.com", password_hash="x", is_active=True, is_admin=False)
        sales = User(username="p2_sales", email="p2_sales@example.com", password_hash="x", is_active=True, is_admin=False)
        db.add_all([admin, finance, sales])
        db.commit()
        db.refresh(admin)
        db.refresh(finance)
        db.refresh(sales)
        set_setting(db, f"user.{finance.id}.billing_role", "finance")
        set_setting(db, f"user.{sales.id}.billing_role", "sales")
        cust = Customer(customer_name="Acme", email="acme@example.com")
        db.add(cust)
        db.commit()
        db.refresh(cust)
        bc = BillingCustomer(
            customer_id=cust.id,
            company_name="Acme Pvt Ltd",
            billing_email="billing@acme.example.com",
            place_of_supply="KA",
            gst_treatment="registered",
        )
        db.add(bc)
        db.commit()
        db.refresh(bc)
        cls.admin = SimpleNamespace(id=admin.id, username=admin.username, email=admin.email, is_active=True, is_admin=True)
        cls.finance = SimpleNamespace(id=finance.id, username=finance.username, email=finance.email, is_active=True, is_admin=False)
        cls.sales = SimpleNamespace(id=sales.id, username=sales.username, email=sales.email, is_active=True, is_admin=False)
        cls.bc_id = bc.id
        db.close()

        app = FastAPI()
        app.include_router(billing_v1.router)
        cls.app = app

        def override_get_db():
            db = cls.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.engine.dispose()
        try:
            os.unlink(_TMP_DB.name)
        except FileNotFoundError:
            pass

    def _as(self, user):
        self.app.dependency_overrides[get_current_user] = lambda: user
        return self.client

    def _create(self, c, **overrides):
        payload = {
            "billing_customer_id": self.bc_id,
            "issue_date": "2026-04-01",
            "due_date": "2026-04-30",
            "currency_code": "INR",
            "exchange_rate": 1,
            "tax_type": "intra_state",
            "place_of_supply": "KA",
            "items": [
                {
                    "description": "Managed Support",
                    "hsn_sac": "998313",
                    "quantity": 2,
                    "unit_price": 100,
                    "discount_amount": 0,
                    "tax_rate": 18,
                }
            ],
        }
        payload.update(overrides)
        r = c.post("/api/v1/billing/invoices", json=payload)
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def test_create_finalize_duplicate_void_invoice(self):
        c = self._as(self.finance)
        inv = self._create(c)
        self.assertEqual(inv["status"], "draft")
        self.assertTrue(inv["number"].startswith("DRAFT-"))
        self.assertAlmostEqual(inv["subtotal"], 200.0)
        self.assertAlmostEqual(inv["tax"], 36.0)
        self.assertAlmostEqual(inv["total"], 236.0)
        self.assertEqual(len(inv["tax_lines"]), 2)
        names = sorted(t["tax_name"] for t in inv["tax_lines"])
        self.assertEqual(names, ["CGST", "SGST"])
        self.assertTrue(all(t["rate"] == 9.0 for t in inv["tax_lines"]))
        self.assertEqual(inv["items"][0]["description"], "Managed Support")
        self.assertAlmostEqual(inv["items"][0]["tax_amount"], 36.0)
        self.assertAlmostEqual(inv["items"][0]["line_total"], 236.0)

        inv_id = inv["id"]
        r = c.post(f"/api/v1/billing/invoices/{inv_id}/finalize")
        self.assertEqual(r.status_code, 200, r.text)
        finalized = r.json()
        self.assertEqual(finalized["status"], "finalized")
        self.assertRegex(finalized["number"], r"^AMB/2026-27/\d{4}$")
        self.assertIsNotNone(finalized["finalized_at"])

        r = c.put(
            f"/api/v1/billing/invoices/{inv_id}",
            json={
                "billing_customer_id": self.bc_id,
                "items": [{"description": "Changed", "quantity": 1, "unit_price": 10, "tax_rate": 18}],
            },
        )
        self.assertEqual(r.status_code, 409, r.text)

        r = c.post(f"/api/v1/billing/invoices/{inv_id}/duplicate")
        self.assertEqual(r.status_code, 201, r.text)
        dup = r.json()
        self.assertNotEqual(dup["id"], inv_id)
        self.assertEqual(dup["status"], "draft")
        self.assertTrue(dup["number"].startswith("DRAFT-"))
        self.assertEqual(len(dup["items"]), 1)
        self.assertEqual(len(dup["tax_lines"]), 2)

        r = c.post(f"/api/v1/billing/invoices/{dup['id']}/void")
        self.assertEqual(r.status_code, 400, r.text)
        r = c.post(f"/api/v1/billing/invoices/{dup['id']}/void", json={"reason": "duplicate cleanup"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["status"], "void")
        self.assertEqual(r.json()["void_reason"], "duplicate cleanup")

        r = c.get(f"/api/v1/billing/invoices/{inv_id}/download")
        self.assertEqual(r.status_code, 200)
        self.assertIn(finalized["number"], r.text)
        self.assertIn("Managed Support", r.text)

    def test_inter_state_uses_igst(self):
        c = self._as(self.finance)
        inv = self._create(
            c,
            tax_type="inter_state",
            items=[{"description": "Consulting", "quantity": 1, "unit_price": 100, "tax_rate": 18}],
        )
        self.assertEqual(len(inv["tax_lines"]), 1)
        self.assertEqual(inv["tax_lines"][0]["tax_name"], "IGST")
        self.assertEqual(inv["tax_lines"][0]["tax_type"], "IGST")
        self.assertAlmostEqual(inv["tax_lines"][0]["rate"], 18.0)
        self.assertAlmostEqual(inv["tax_lines"][0]["tax_amount"], 18.0)
        self.assertAlmostEqual(inv["total"], 118.0)

    def test_tax_inclusive_discount_and_non_taxable(self):
        c = self._as(self.finance)
        inclusive = self._create(
            c,
            is_tax_inclusive=True,
            items=[{"description": "Inclusive bundle", "quantity": 1, "unit_price": 118, "tax_rate": 18}],
        )
        self.assertAlmostEqual(inclusive["subtotal"], 100.0)
        self.assertAlmostEqual(inclusive["tax"], 18.0)
        self.assertAlmostEqual(inclusive["total"], 118.0)

        discounted = self._create(
            c,
            items=[{"description": "Discounted", "quantity": 2, "unit_price": 100, "discount_amount": 20, "tax_rate": 18}],
        )
        self.assertAlmostEqual(discounted["subtotal"], 180.0)
        self.assertAlmostEqual(discounted["discount_total"], 20.0)
        self.assertAlmostEqual(discounted["tax"], 32.4)
        self.assertAlmostEqual(discounted["total"], 212.4)

        non_tax = self._create(
            c,
            tax_type="none",
            items=[{"description": "Exempt supply", "quantity": 1, "unit_price": 500, "tax_rate": 18}],
        )
        self.assertAlmostEqual(non_tax["tax"], 0.0)
        self.assertAlmostEqual(non_tax["total"], 500.0)
        self.assertEqual(non_tax["tax_lines"], [])

    def test_duplicate_number_rejected_and_send_email(self):
        c = self._as(self.finance)
        self._create(c, number="CUSTOM-100")
        r = c.post(
            "/api/v1/billing/invoices",
            json={
                "billing_customer_id": self.bc_id,
                "number": "CUSTOM-100",
                "items": [{"description": "Dup", "quantity": 1, "unit_price": 10}],
            },
        )
        self.assertEqual(r.status_code, 409, r.text)

        inv = self._create(c)
        sent_calls = []

        def fake_send(db, to_email, subject, html_body, cc_emails=None, bcc_emails=None):
            sent_calls.append(
                {"to_email": to_email, "subject": subject, "html_body": html_body, "cc_emails": cc_emails}
            )
            return SimpleNamespace(success=True, status="sent", error=None)

        with patch.object(billing_v1, "send_html_email", side_effect=fake_send):
            r = c.post(
                f"/api/v1/billing/invoices/{inv['id']}/send",
                json={"cc": ["cc@acme.example.com"], "message": "Please find your invoice."},
            )
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertEqual(data["status"], "sent")
        self.assertIsNotNone(data["sent_at"])
        self.assertRegex(data["number"], r"^AMB/2026-27/\d{4}$")
        self.assertEqual(len(sent_calls), 1)
        self.assertEqual(sent_calls[0]["to_email"], "billing@acme.example.com")
        self.assertEqual(sent_calls[0]["cc_emails"], ["cc@acme.example.com"])
        self.assertIn(data["number"], sent_calls[0]["html_body"])
        self.assertIn("Please find your invoice.", sent_calls[0]["html_body"])

    def test_sales_role_read_only(self):
        finance_client = self._as(self.finance)
        inv = self._create(finance_client)

        sales_client = self._as(self.sales)
        self.assertEqual(sales_client.get("/api/v1/billing/invoices").status_code, 200)
        self.assertEqual(sales_client.get(f"/api/v1/billing/invoices/{inv['id']}").status_code, 200)
        r = sales_client.post(
            "/api/v1/billing/invoices",
            json={"billing_customer_id": self.bc_id, "items": [{"description": "x", "quantity": 1}]},
        )
        self.assertEqual(r.status_code, 403, r.text)
        r = sales_client.post(f"/api/v1/billing/invoices/{inv['id']}/finalize")
        self.assertEqual(r.status_code, 403, r.text)

    def test_migration_011_upgrade_downgrade_matches_models(self):
        import importlib.util

        from alembic.migration import MigrationContext
        from alembic.operations import Operations
        from sqlalchemy import inspect, text

        from app.models.billing_documents import BillingInvoiceItem, BillingInvoiceTax

        engine = create_engine("sqlite://")
        raw_conn = engine.connect()
        try:
            raw_conn.execute(text("CREATE TABLE invoices (id INTEGER PRIMARY KEY, number VARCHAR(60))"))
            ctx = MigrationContext.configure(raw_conn)
            spec = importlib.util.spec_from_file_location(
                "m011", REPO_ROOT / "migrations" / "versions" / "011_billing_invoice_phase2.py"
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.op = Operations(ctx)
            module.upgrade()

            insp = inspect(raw_conn)
            self.assertEqual(
                {c["name"] for c in insp.get_columns("billing_invoice_items")},
                set(BillingInvoiceItem.__table__.columns.keys()),
            )
            self.assertEqual(
                {c["name"] for c in insp.get_columns("billing_invoice_taxes")},
                set(BillingInvoiceTax.__table__.columns.keys()),
            )
            for col in [
                "currency_code",
                "exchange_rate",
                "tax_type",
                "place_of_supply",
                "gst_treatment",
                "is_tax_inclusive",
                "discount_total",
                "finalized_at",
                "sent_at",
                "voided_at",
                "void_reason",
            ]:
                self.assertIn(col, {c["name"] for c in insp.get_columns("invoices")})

            module.downgrade()
            insp = inspect(raw_conn)
            self.assertNotIn("billing_invoice_items", insp.get_table_names())
            self.assertNotIn("billing_invoice_taxes", insp.get_table_names())
            self.assertEqual([c["name"] for c in insp.get_columns("invoices")], ["id", "number"])
        finally:
            raw_conn.close()
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
