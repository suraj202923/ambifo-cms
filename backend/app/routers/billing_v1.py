"""Billing foundation: company settings, currency, exchange rates, permissions, audit.

Phase 1 foundation only. Existing /api/billing endpoints remain compatibility layer.
"""

import json
import uuid
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models.billing import BillingCustomer, Invoice
from ..models.billing_documents import BillingInvoiceItem, BillingInvoiceTax
from ..models.billing_foundation import (
    BillingAuditLog,
    BillingCompanySetting,
    BillingCurrency,
    BillingExchangeRate,
    BillingSequence,
)
from ..models.user import User
from ..schemas.billing import (
    BillingInvoiceDocumentIn,
    BillingInvoiceDocumentOut,
    BillingInvoiceItemOut,
    BillingInvoiceSendIn,
    BillingInvoiceTaxOut,
    BillingInvoiceVoidIn,
)
from ..services.email_sender import send_html_email
from ..services.settings import get_setting, set_setting

router = APIRouter(prefix="/api/v1/billing", tags=["billing-v1"])



def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _json_dump(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, default=str, ensure_ascii=False)


# role is stored in SystemSetting key user.{id}.billing_role (admin|finance|sales)


def get_user_billing_role(db: Session, user: User) -> str:
    if user.is_admin:
        return "admin"
    raw = get_setting(db, f"user.{user.id}.billing_role", "sales").strip().lower()
    if raw in {"admin", "finance", "sales"}:
        return raw
    return "sales"


def require_billing_role(*allowed: str):
    def dep(
        db: Session = Depends(get_db),
        user: User = Depends(get_current_user),
    ) -> User:
        role = get_user_billing_role(db, user)
        if role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Billing permission required")
        user.billing_role = role  # type: ignore[attr-defined]
        return user

    return dep


def log_billing_audit(
    db: Session,
    *,
    entity_type: str,
    entity_id: str | int,
    action: str,
    actor: User | None,
    old_values: Any = None,
    new_values: Any = None,
    details: str | None = None,
) -> None:
    row = BillingAuditLog(
        entity_type=entity_type,
        entity_id=str(entity_id),
        action=action,
        actor_user_id=actor.id if actor else None,
        actor_username=actor.username if actor else None,
        old_values_json=_json_dump(old_values),
        new_values_json=_json_dump(new_values),
        details=details,
        created_at=now_utc(),
    )
    db.add(row)


require_billing_read = require_billing_role("admin", "finance", "sales")
require_billing_manage = require_billing_role("admin", "finance")


# ------------------------------------------------------------------ schemas
class CompanySettingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_name: str
    legal_name: str | None = None
    trade_name: str | None = None
    gstin: str | None = None
    pan: str | None = None
    email: str | None = None
    phone: str | None = None
    website: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    state_code: str | None = None
    postal_code: str | None = None
    country: str | None = None
    logo_url: str | None = None
    invoice_prefix: str
    estimate_prefix: str
    credit_note_prefix: str
    debit_note_prefix: str
    payment_prefix: str
    fiscal_year_start_month: int
    default_currency: str
    payment_terms_days: int
    invoice_terms: str | None = None
    payment_instructions: str | None = None
    bank_name: str | None = None
    bank_account_name: str | None = None
    bank_account_number: str | None = None
    bank_ifsc: str | None = None
    bank_swift: str | None = None
    updated_by: str | None = None
    created_at: datetime
    updated_at: datetime


class CompanySettingUpdate(BaseModel):
    company_name: str | None = None
    legal_name: str | None = None
    trade_name: str | None = None
    gstin: str | None = None
    pan: str | None = None
    email: str | None = None
    phone: str | None = None
    website: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    state_code: str | None = None
    postal_code: str | None = None
    country: str | None = None
    logo_url: str | None = None
    invoice_prefix: str | None = Field(default=None, max_length=20)
    estimate_prefix: str | None = Field(default=None, max_length=20)
    credit_note_prefix: str | None = Field(default=None, max_length=20)
    debit_note_prefix: str | None = Field(default=None, max_length=20)
    payment_prefix: str | None = Field(default=None, max_length=20)
    fiscal_year_start_month: int | None = Field(default=None, ge=1, le=12)
    default_currency: str | None = Field(default=None, max_length=10)
    payment_terms_days: int | None = Field(default=None, ge=0, le=365)
    invoice_terms: str | None = None
    payment_instructions: str | None = None
    bank_name: str | None = None
    bank_account_name: str | None = None
    bank_account_number: str | None = None
    bank_ifsc: str | None = None
    bank_swift: str | None = None


class CurrencyIn(BaseModel):
    code: str = Field(min_length=3, max_length=10)
    name: str = Field(min_length=1, max_length=120)
    symbol: str | None = Field(default=None, max_length=16)
    precision: int = Field(default=2, ge=0, le=6)
    is_active: bool = True


class CurrencyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str
    symbol: str | None = None
    precision: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ExchangeRateIn(BaseModel):
    base_currency: str = Field(min_length=3, max_length=10)
    quote_currency: str = Field(min_length=3, max_length=10)
    rate: Decimal = Field(gt=0)
    effective_at: date
    source: str = Field(default="manual", max_length=80)
    is_active: bool = True


class ExchangeRateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    base_currency: str
    quote_currency: str
    rate: Decimal
    effective_at: date
    source: str
    created_by: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class BillingRoleOut(BaseModel):
    user_id: int
    username: str
    is_admin: bool
    billing_role: str


class BillingRoleUpdate(BaseModel):
    billing_role: str = Field(pattern="^(admin|finance|sales)$")


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    entity_type: str
    entity_id: str
    action: str
    actor_user_id: int | None = None
    actor_username: str | None = None
    old_values_json: str | None = None
    new_values_json: str | None = None
    details: str | None = None
    created_at: datetime


# ------------------------------------------------------------------ helpers
def _get_or_create_company_settings(db: Session) -> BillingCompanySetting:
    row = db.query(BillingCompanySetting).order_by(BillingCompanySetting.id.asc()).first()
    if row:
        return row
    row = BillingCompanySetting()
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _ensure_default_currencies(db: Session) -> None:
    if db.query(BillingCurrency).count() > 0:
        return
    defaults = [
        ("INR", "Indian Rupee", "₹", 2),
        ("USD", "US Dollar", "$", 2),
        ("EUR", "Euro", "€", 2),
        ("GBP", "British Pound", "£", 2),
        ("AED", "UAE Dirham", "AED", 2),
        ("SGD", "Singapore Dollar", "S$", 2),
    ]
    for code, name, symbol, precision in defaults:
        db.add(BillingCurrency(code=code, name=name, symbol=symbol, precision=precision, is_active=True))
    db.commit()


# ------------------------------------------------------------------ access
@router.get("/me/access", response_model=BillingRoleOut)
def my_billing_access(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    role = get_user_billing_role(db, user)
    return BillingRoleOut(user_id=user.id, username=user.username, is_admin=user.is_admin, billing_role=role)


@router.get("/users/{user_id}/role", response_model=BillingRoleOut)
def get_billing_role(
    user_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role = "admin" if user.is_admin else get_setting(db, f"user.{user_id}.billing_role", "sales")
    return BillingRoleOut(user_id=user.id, username=user.username, is_admin=user.is_admin, billing_role=role)


@router.put("/users/{user_id}/role", response_model=BillingRoleOut)
def set_billing_role(
    user_id: int,
    payload: BillingRoleUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role = payload.billing_role
    if user.is_admin:
        role = "admin"
    old = get_setting(db, f"user.{user_id}.billing_role", "sales")
    set_setting(db, f"user.{user_id}.billing_role", role)
    log_billing_audit(
        db,
        entity_type="user_billing_role",
        entity_id=user_id,
        action="update_role",
        actor=admin,
        old_values={"billing_role": old},
        new_values={"billing_role": role},
    )
    db.commit()
    return BillingRoleOut(user_id=user.id, username=user.username, is_admin=user.is_admin, billing_role=role)


# ------------------------------------------------------------------ company settings
@router.get("/settings/company", response_model=CompanySettingOut)
def get_company_settings(
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    return _get_or_create_company_settings(db)


@router.put("/settings/company", response_model=CompanySettingOut)
def update_company_settings(
    payload: CompanySettingUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_billing_manage),
):
    row = _get_or_create_company_settings(db)
    old = CompanySettingOut.model_validate(row).model_dump(mode="json")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(row, key, value)
    row.updated_by = user.username
    row.updated_at = now_utc()
    db.add(row)
    log_billing_audit(
        db,
        entity_type="billing_company_settings",
        entity_id=row.id,
        action="update",
        actor=user,
        old_values=old,
        new_values={**old, **data},
    )
    db.commit()
    db.refresh(row)
    return row


# ------------------------------------------------------------------ currencies
@router.get("/currencies", response_model=list[CurrencyOut])
def list_currencies(
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    _ensure_default_currencies(db)
    q = db.query(BillingCurrency)
    if active_only:
        q = q.filter(BillingCurrency.is_active.is_(True))
    return q.order_by(BillingCurrency.code.asc()).all()


@router.post("/currencies", response_model=CurrencyOut, status_code=status.HTTP_201_CREATED)
def create_currency(
    payload: CurrencyIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_billing_manage),
):
    code = payload.code.upper().strip()
    existing = db.query(BillingCurrency).filter(BillingCurrency.code == code).first()
    if existing:
        raise HTTPException(status_code=409, detail="Currency already exists")
    row = BillingCurrency(
        code=code,
        name=payload.name.strip(),
        symbol=payload.symbol,
        precision=payload.precision,
        is_active=payload.is_active,
    )
    db.add(row)
    db.flush()
    log_billing_audit(db, entity_type="billing_currency", entity_id=row.id, action="create", actor=user, new_values=payload.model_dump())
    db.commit()
    db.refresh(row)
    return row


@router.put("/currencies/{currency_id}", response_model=CurrencyOut)
def update_currency(
    currency_id: int,
    payload: CurrencyIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_billing_manage),
):
    row = db.get(BillingCurrency, currency_id)
    if not row:
        raise HTTPException(status_code=404, detail="Currency not found")
    code = payload.code.upper().strip()
    clash = db.query(BillingCurrency).filter(BillingCurrency.code == code, BillingCurrency.id != currency_id).first()
    if clash:
        raise HTTPException(status_code=409, detail="Currency code already exists")
    old = CurrencyOut.model_validate(row).model_dump(mode="json")
    row.code = code
    row.name = payload.name.strip()
    row.symbol = payload.symbol
    row.precision = payload.precision
    row.is_active = payload.is_active
    row.updated_at = now_utc()
    log_billing_audit(db, entity_type="billing_currency", entity_id=row.id, action="update", actor=user, old_values=old, new_values=CurrencyOut.model_validate(row).model_dump(mode="json"))
    db.commit()
    db.refresh(row)
    return row


# ------------------------------------------------------------------ exchange rates
@router.get("/exchange-rates", response_model=list[ExchangeRateOut])
def list_exchange_rates(
    base_currency: str | None = Query(default=None),
    quote_currency: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    q = db.query(BillingExchangeRate)
    if base_currency:
        q = q.filter(BillingExchangeRate.base_currency == base_currency.upper())
    if quote_currency:
        q = q.filter(BillingExchangeRate.quote_currency == quote_currency.upper())
    return q.order_by(desc(BillingExchangeRate.effective_at), desc(BillingExchangeRate.id)).limit(500).all()


@router.post("/exchange-rates", response_model=ExchangeRateOut, status_code=status.HTTP_201_CREATED)
def create_exchange_rate(
    payload: ExchangeRateIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_billing_manage),
):
    base = payload.base_currency.upper().strip()
    quote = payload.quote_currency.upper().strip()
    if base == quote:
        raise HTTPException(status_code=400, detail="Base and quote currency must differ")
    row = BillingExchangeRate(
        base_currency=base,
        quote_currency=quote,
        rate=payload.rate,
        effective_at=payload.effective_at,
        source=payload.source.strip() or "manual",
        created_by=user.username,
        is_active=payload.is_active,
    )
    db.add(row)
    db.flush()
    log_billing_audit(db, entity_type="billing_exchange_rate", entity_id=row.id, action="create", actor=user, new_values=payload.model_dump(mode="json"))
    db.commit()
    db.refresh(row)
    return row


# ------------------------------------------------------------------ audit logs
@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    entity_type: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    q = db.query(BillingAuditLog)
    if entity_type:
        q = q.filter(BillingAuditLog.entity_type == entity_type)
    if entity_id:
        q = q.filter(BillingAuditLog.entity_id == entity_id)
    return q.order_by(desc(BillingAuditLog.created_at), desc(BillingAuditLog.id)).limit(limit).all()


def _normalize_tax_type(value: str) -> str:
    return {"cgst_sgst": "intra_state", "igst": "inter_state"}.get(value, value)


def _normalize_invoice_payload(payload: BillingInvoiceDocumentIn) -> BillingInvoiceDocumentIn:
    if not payload.items:
        raise HTTPException(status_code=400, detail="Invoice must have at least one item")
    if payload.number is not None and not payload.number.strip():
        raise HTTPException(status_code=400, detail="Invoice number cannot be blank")
    return payload


def _ensure_editable(invoice: Invoice) -> None:
    if invoice.status != "draft":
        raise HTTPException(status_code=409, detail="Only draft invoices can be edited")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _is_taxable(invoice: Invoice) -> bool:
    if invoice.tax_type == "none":
        return False
    if invoice.tax_type == "export":
        return (invoice.gst_treatment or "").strip().lower() in {"igst", "export_with_gst", "taxable"}
    return True


def _is_inter_state(invoice: Invoice) -> bool:
    if invoice.tax_type in {"inter_state", "igst"}:
        return True
    return invoice.tax_type == "export" and _is_taxable(invoice)


def _fiscal_year_label(issue_date: date, start_month: int = 4) -> str:
    start_month = start_month if 1 <= start_month <= 12 else 4
    start_year = issue_date.year if issue_date.month >= start_month else issue_date.year - 1
    end_year_short = str((start_year + 1) % 100).zfill(2)
    return f"{start_year}-{end_year_short}"


def _next_invoice_number(db: Session, prefix: str, issue_date: date, fiscal_start_month: int = 4) -> str:
    label = _fiscal_year_label(issue_date, fiscal_start_month)
    stmt = (
        select(BillingSequence)
        .where(BillingSequence.document_type == "invoice", BillingSequence.fiscal_year == label)
        .with_for_update()
    )
    seq = db.execute(stmt).scalar_one_or_none()
    if seq is None:
        seq = BillingSequence(
            document_type="invoice",
            fiscal_year=label,
            prefix=prefix,
            next_number=1,
            padding=4,
        )
        db.add(seq)
        db.flush()
    num = int(seq.next_number or 1)
    seq.next_number = num + 1
    seq.updated_at = now_utc()
    db.add(seq)
    return f"{prefix}/{label}/{str(num).zfill(seq.padding or 4)}"


def _compute_invoice(
    invoice: Invoice,
    items_in: list[BillingInvoiceItem],
) -> tuple[list[BillingInvoiceItem], list[BillingInvoiceTax], dict[str, Decimal]]:
    taxable = _is_taxable(invoice)
    subtotal = Decimal("0.00")
    discount_total = Decimal("0.00")
    tax_total = Decimal("0.00")
    by_rate: dict[Decimal, dict[str, Decimal]] = {}

    for idx, item in enumerate(items_in):
        qty = Decimal(str(item.quantity or 0))
        price = Decimal(str(item.unit_price or 0))
        discount = Decimal(str(item.discount_amount or 0))
        rate = Decimal(str(item.tax_rate or 0))

        gross = qty * price
        line_base = max(gross - discount, Decimal("0"))
        if taxable and rate > 0 and invoice.is_tax_inclusive:
            line_total = _q2(line_base)
            line_subtotal = _q2(line_base / (Decimal("1") + rate / Decimal("100")))
            line_tax = line_total - line_subtotal
        else:
            line_subtotal = _q2(line_base)
            line_tax = _q2(line_base * rate / Decimal("100")) if taxable else Decimal("0.00")
            line_total = line_subtotal + line_tax

        item.sort_order = item.sort_order if item.sort_order else idx
        item.quantity = qty
        item.unit_price = price
        item.discount_amount = _q2(discount)
        item.tax_rate = rate
        item.tax_amount = line_tax
        item.line_total = line_total

        subtotal += line_subtotal
        discount_total += _q2(discount)
        tax_total += line_tax

        if taxable and rate > 0:
            bucket = by_rate.setdefault(rate, {"taxable": Decimal("0"), "tax": Decimal("0")})
            bucket["taxable"] += line_base
            bucket["tax"] += line_tax

    tax_lines: list[BillingInvoiceTax] = []
    if taxable:
        for rate, vals in sorted(by_rate.items()):
            taxable_amt = _q2(vals["taxable"])
            if _is_inter_state(invoice):
                tax_lines.append(
                    BillingInvoiceTax(
                        invoice_id=invoice.id,
                        item_id=None,
                        tax_name="IGST",
                        tax_type="IGST",
                        rate=rate,
                        taxable_amount=taxable_amt,
                        tax_amount=_q2(vals["tax"]),
                    )
                )
            else:
                half_rate = rate / Decimal("2")
                half_tax = _q2(vals["tax"] / Decimal("2"))
                tax_lines.append(
                    BillingInvoiceTax(
                        invoice_id=invoice.id,
                        item_id=None,
                        tax_name="CGST",
                        tax_type="CGST",
                        rate=half_rate,
                        taxable_amount=taxable_amt,
                        tax_amount=half_tax,
                    )
                )
                tax_lines.append(
                    BillingInvoiceTax(
                        invoice_id=invoice.id,
                        item_id=None,
                        tax_name="SGST",
                        tax_type="SGST",
                        rate=half_rate,
                        taxable_amount=taxable_amt,
                        tax_amount=_q2(vals["tax"]) - half_tax,
                    )
                )

    line_tax_sum = sum((t.tax_amount for t in tax_lines), Decimal("0.00"))
    tax_amount = line_tax_sum if tax_lines else tax_total
    totals = {
        "subtotal": _q2(subtotal),
        "discount_total": _q2(discount_total),
        "tax": _q2(tax_amount),
        "total": _q2(subtotal + tax_amount),
    }
    return items_in, tax_lines, totals


def _invoice_to_out(invoice: Invoice) -> BillingInvoiceDocumentOut:
    customer = invoice.billing_customer
    customer_name = (customer.company_name or customer.customer_name) if customer else None
    return BillingInvoiceDocumentOut(
        id=invoice.id,
        number=invoice.number,
        billing_customer_id=invoice.billing_customer_id,
        billing_customer_name=customer_name,
        issue_date=invoice.issue_date,
        due_date=invoice.due_date,
        currency_code=invoice.currency_code or "INR",
        exchange_rate=float(invoice.exchange_rate or 1),
        tax_type=invoice.tax_type or "intra_state",
        place_of_supply=invoice.place_of_supply,
        gst_treatment=invoice.gst_treatment,
        is_tax_inclusive=bool(invoice.is_tax_inclusive),
        subtotal=float(invoice.subtotal or 0),
        discount_total=float(invoice.discount_total or 0),
        tax=float(invoice.tax or 0),
        total=float(invoice.total or 0),
        status=invoice.status,
        notes=invoice.notes,
        finalized_at=invoice.finalized_at,
        sent_at=invoice.sent_at,
        voided_at=invoice.voided_at,
        void_reason=invoice.void_reason,
        created_at=invoice.created_at,
        updated_at=invoice.updated_at,
        items=[
            BillingInvoiceItemOut.model_validate(i)
            for i in sorted(invoice.items, key=lambda x: (x.sort_order or 0, x.id or 0))
        ],
        tax_lines=[
            BillingInvoiceTaxOut.model_validate(t)
            for t in sorted(invoice.tax_lines, key=lambda x: (x.tax_name, float(x.rate or 0), x.id or 0))
        ],
    )


def _get_invoice_or_404(db: Session, invoice_id: int) -> Invoice:
    invoice = db.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


def _render_invoice_body(invoice: Invoice, company: BillingCompanySetting | None) -> str:
    company_name = escape(company.legal_name or company.company_name if company else "Ambifo")
    company_gstin = escape(company.gstin or "") if company else ""
    customer = invoice.billing_customer
    raw_customer_name = (customer.company_name or customer.customer_name) if customer else f"Customer #{invoice.billing_customer_id}"
    customer_name = escape(raw_customer_name or f"Customer #{invoice.billing_customer_id}")
    customer_gstin = escape(customer.tax_id or "") if customer else ""
    rows = ""
    for it in sorted(invoice.items, key=lambda x: (x.sort_order or 0, x.id or 0)):
        rows += (
            f"<tr><td>{escape(it.description)}</td><td>{escape(it.hsn_sac or '')}</td>"
            f"<td style='text-align:right'>{float(it.quantity or 0):g}</td>"
            f"<td style='text-align:right'>{float(it.unit_price or 0):.2f}</td>"
            f"<td style='text-align:right'>{float(it.discount_amount or 0):.2f}</td>"
            f"<td style='text-align:right'>{float(it.tax_rate or 0):g}%</td>"
            f"<td style='text-align:right'>{float(it.line_total or 0):.2f}</td></tr>"
        )
    taxes = ""
    for t in sorted(invoice.tax_lines, key=lambda x: (x.tax_name, float(x.rate or 0), x.id or 0)):
        taxes += (
            f"<tr><td>{escape(t.tax_name)} ({float(t.rate or 0):g}%)</td>"
            f"<td style='text-align:right'>{float(t.taxable_amount or 0):.2f}</td>"
            f"<td style='text-align:right'>{float(t.tax_amount or 0):.2f}</td></tr>"
        )
    number_label = escape(invoice.number) if invoice.number and not invoice.number.startswith("DRAFT-") else f"Draft #{invoice.id}"
    currency = escape(invoice.currency_code or "INR")
    return f"""<div style="font-family:Arial,sans-serif;color:#111;">
  <h2 style="margin-bottom:4px;">{company_name}</h2>
  <div style="color:#555;">GSTIN: {company_gstin}</div>
  <h3>Tax Invoice {number_label}</h3>
  <p><strong>Bill To:</strong> {customer_name}{f" ({customer_gstin})" if customer_gstin else ""}<br/>
  <strong>Issue Date:</strong> {invoice.issue_date or ''} &nbsp; <strong>Due Date:</strong> {invoice.due_date or ''}<br/>
  <strong>Currency:</strong> {currency} &nbsp; <strong>Place of Supply:</strong> {escape(invoice.place_of_supply or '')}</p>
  <table style="width:100%;border-collapse:collapse;" cellpadding="6" border="1">
    <thead><tr><th>Description</th><th>HSN/SAC</th><th>Qty</th><th>Rate</th><th>Discount</th><th>GST</th><th>Amount</th></tr></thead>
    <tbody>{rows or '<tr><td colspan="7">No items</td></tr>'}</tbody>
  </table>
  <table style="width:320px;margin-top:12px;margin-left:auto;border-collapse:collapse;" cellpadding="6" border="1">
    <tr><td>Subtotal</td><td style="text-align:right;">{float(invoice.subtotal or 0):.2f}</td></tr>
    <tr><td>Discount</td><td style="text-align:right;">{float(invoice.discount_total or 0):.2f}</td></tr>
    <tr><td>Tax</td><td style="text-align:right;">{float(invoice.tax or 0):.2f}</td></tr>
    <tr><th>Total ({currency})</th><th style="text-align:right;">{float(invoice.total or 0):.2f}</th></tr>
  </table>
  <h4>Tax Summary</h4>
  <table style="width:100%;max-width:480px;border-collapse:collapse;" cellpadding="6" border="1">
    <thead><tr><th>Tax</th><th>Taxable</th><th>Amount</th></tr></thead>
    <tbody>{taxes or '<tr><td colspan="3">No GST applicable</td></tr>'}</tbody>
  </table>
  {f"<p><strong>Notes:</strong> {escape(invoice.notes)}</p>" if invoice.notes else ""}
</div>"""


def _render_invoice_html(invoice: Invoice, company: BillingCompanySetting | None) -> str:
    body = _render_invoice_body(invoice, company)
    title = escape(invoice.number) if invoice.number else f"Invoice-{invoice.id}"
    return (
        f"<!doctype html><html><head><meta charset='utf-8'><title>{title}</title>"
        "<style>body{font-family:Arial,sans-serif;margin:24px;color:#111}th,td{border:1px solid #ddd;padding:8px;font-size:13px}th{background:#f6f7fb;text-align:left}</style>"
        f"</head><body>{body}</body></html>"
    )


def _apply_invoice_payload(
    db: Session,
    invoice: Invoice,
    payload: BillingInvoiceDocumentIn,
    actor: User,
    *,
    is_new: bool,
) -> Invoice:
    payload = _normalize_invoice_payload(payload)
    customer = db.get(BillingCustomer, payload.billing_customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Billing customer not found")
    company = _get_or_create_company_settings(db)
    issue_date = payload.issue_date or invoice.issue_date or date.today()

    if payload.number:
        new_number = payload.number.strip()
        existing = db.query(Invoice).filter(Invoice.number == new_number, Invoice.id != invoice.id).first()
        if existing:
            raise HTTPException(status_code=409, detail="Invoice number already exists")
        invoice.number = new_number
    elif not invoice.number:
        invoice.number = f"DRAFT-{uuid.uuid4().hex[:12].upper()}"

    invoice.billing_customer_id = customer.id
    invoice.issue_date = issue_date
    invoice.due_date = payload.due_date
    invoice.currency_code = (payload.currency_code or company.default_currency or "INR").strip().upper()
    invoice.exchange_rate = Decimal(str(payload.exchange_rate or 1))
    invoice.tax_type = _normalize_tax_type(payload.tax_type)
    invoice.place_of_supply = payload.place_of_supply or customer.place_of_supply
    invoice.gst_treatment = payload.gst_treatment or customer.gst_treatment
    invoice.is_tax_inclusive = bool(payload.is_tax_inclusive)
    invoice.notes = payload.notes
    if is_new:
        invoice.status = "draft"

    invoice.items.clear()
    invoice.tax_lines.clear()
    db.flush()

    items = [
        BillingInvoiceItem(
            description=item_in.description.strip(),
            hsn_sac=item_in.hsn_sac,
            quantity=Decimal(str(item_in.quantity)),
            unit_price=Decimal(str(item_in.unit_price)),
            discount_amount=Decimal(str(item_in.discount_amount)),
            tax_rate=Decimal(str(item_in.tax_rate)),
            tax_amount=Decimal("0"),
            line_total=Decimal("0"),
            sort_order=item_in.sort_order or idx,
        )
        for idx, item_in in enumerate(payload.items)
    ]
    computed_items, tax_lines, totals = _compute_invoice(invoice, items)
    for item in computed_items:
        invoice.items.append(item)
    for tax in tax_lines:
        invoice.tax_lines.append(tax)

    invoice.subtotal = float(totals["subtotal"])
    invoice.discount_total = totals["discount_total"]
    invoice.tax = float(totals["tax"])
    invoice.total = float(totals["total"])
    invoice.updated_at = now_utc()
    db.add(invoice)
    db.flush()

    log_billing_audit(
        db,
        entity_type="invoice",
        entity_id=invoice.id,
        action="create" if is_new else "update",
        actor=actor,
        new_values={"number": invoice.number, "total": invoice.total, "status": invoice.status},
    )
    return invoice


# ------------------------------------------------------------------ invoices (Phase 2)
@router.get("/invoices", response_model=list[BillingInvoiceDocumentOut])
def list_billing_invoices(
    status_filter: str | None = Query(default=None, alias="status"),
    billing_customer_id: int | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    query = db.query(Invoice)
    if status_filter:
        query = query.filter(Invoice.status == status_filter)
    if billing_customer_id:
        query = query.filter(Invoice.billing_customer_id == billing_customer_id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.outerjoin(BillingCustomer, BillingCustomer.id == Invoice.billing_customer_id).filter(
            (Invoice.number.ilike(like)) | (BillingCustomer.company_name.ilike(like))
        )
    rows = query.order_by(desc(Invoice.created_at), desc(Invoice.id)).offset(offset).limit(limit).all()
    return [_invoice_to_out(r) for r in rows]


@router.post("/invoices", response_model=BillingInvoiceDocumentOut, status_code=status.HTTP_201_CREATED)
def create_billing_invoice(
    payload: BillingInvoiceDocumentIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_billing_manage),
):
    payload = _normalize_invoice_payload(payload)
    if payload.number:
        duplicate = db.query(Invoice).filter(Invoice.number == payload.number.strip()).first()
        if duplicate:
            raise HTTPException(status_code=409, detail="Invoice number already exists")
    invoice = Invoice(
        status="draft",
        number=(payload.number.strip() if payload.number else f"DRAFT-{uuid.uuid4().hex[:12].upper()}"),
        billing_customer_id=payload.billing_customer_id,
    )
    db.add(invoice)
    db.flush()
    _apply_invoice_payload(db, invoice, payload, user, is_new=True)
    db.commit()
    db.refresh(invoice)
    return _invoice_to_out(invoice)


@router.get("/invoices/{invoice_id}", response_model=BillingInvoiceDocumentOut)
def get_billing_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    return _invoice_to_out(_get_invoice_or_404(db, invoice_id))


@router.put("/invoices/{invoice_id}", response_model=BillingInvoiceDocumentOut)
def update_billing_invoice(
    invoice_id: int,
    payload: BillingInvoiceDocumentIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_billing_manage),
):
    invoice = _get_invoice_or_404(db, invoice_id)
    _ensure_editable(invoice)
    _apply_invoice_payload(db, invoice, payload, user, is_new=False)
    db.commit()
    db.refresh(invoice)
    return _invoice_to_out(invoice)


def _assign_official_number(db: Session, invoice: Invoice) -> None:
    invoice.issue_date = invoice.issue_date or date.today()
    if not invoice.number or invoice.number.startswith("DRAFT-"):
        company = _get_or_create_company_settings(db)
        prefix = company.invoice_prefix or "AMB"
        invoice.number = _next_invoice_number(
            db,
            prefix=prefix,
            issue_date=invoice.issue_date,
            fiscal_start_month=company.fiscal_year_start_month or 4,
        )


@router.post("/invoices/{invoice_id}/finalize", response_model=BillingInvoiceDocumentOut)
def finalize_billing_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_billing_manage),
):
    invoice = _get_invoice_or_404(db, invoice_id)
    if invoice.status != "draft":
        raise HTTPException(status_code=409, detail=f"Cannot finalize invoice in status '{invoice.status}'")
    if not invoice.items:
        raise HTTPException(status_code=400, detail="Invoice must have at least one item")
    _assign_official_number(db, invoice)
    invoice.status = "finalized"
    invoice.finalized_at = now_utc()
    invoice.updated_at = now_utc()
    log_billing_audit(
        db,
        entity_type="invoice",
        entity_id=invoice.id,
        action="finalize",
        actor=user,
        new_values={"number": invoice.number, "status": invoice.status},
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return _invoice_to_out(invoice)


@router.post("/invoices/{invoice_id}/send", response_model=BillingInvoiceDocumentOut)
def send_billing_invoice(
    invoice_id: int,
    payload: BillingInvoiceSendIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_billing_manage),
):
    invoice = _get_invoice_or_404(db, invoice_id)
    if invoice.status in {"void", "cancelled"}:
        raise HTTPException(status_code=409, detail=f"Cannot send invoice in status '{invoice.status}'")
    customer = invoice.billing_customer
    recipient = (
        payload.recipient_email
        or (customer.billing_email if customer else None)
        or (customer.customer.email if customer and customer.customer else None)
    )
    if not recipient:
        raise HTTPException(status_code=400, detail="No recipient email found for this invoice")

    _assign_official_number(db, invoice)
    if not invoice.finalized_at:
        invoice.finalized_at = now_utc()
    company = _get_or_create_company_settings(db)
    subject = payload.subject or f"Invoice {invoice.number} from {company.legal_name or company.company_name or 'Ambifo'}"
    html_body = _render_invoice_body(invoice, company)
    message = (payload.message or "").strip()
    if message:
        html_body = f"<p>{escape(message)}</p>" + html_body

    result = send_html_email(
        db,
        to_email=recipient,
        subject=subject,
        html_body=html_body,
        cc_emails=payload.cc,
    )
    if not result.success:
        raise HTTPException(status_code=502, detail=f"Failed to send invoice email: {result.error or result.status}")

    if payload.mark_sent and invoice.status != "paid":
        invoice.status = "sent"
        invoice.sent_at = now_utc()
    invoice.updated_at = now_utc()
    log_billing_audit(
        db,
        entity_type="invoice",
        entity_id=invoice.id,
        action="send",
        actor=user,
        new_values={"recipient": recipient, "status": invoice.status, "email_status": result.status},
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return _invoice_to_out(invoice)


@router.post("/invoices/{invoice_id}/void", response_model=BillingInvoiceDocumentOut)
def void_billing_invoice(
    invoice_id: int,
    payload: BillingInvoiceVoidIn | None = None,
    reason: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(require_billing_manage),
):
    reason_text = ((payload.reason if payload else None) or reason or "").strip()
    if not reason_text:
        raise HTTPException(status_code=400, detail="Void reason is required")
    invoice = _get_invoice_or_404(db, invoice_id)
    if invoice.status == "paid":
        raise HTTPException(status_code=409, detail="Paid invoice cannot be voided")
    if invoice.status == "void":
        raise HTTPException(status_code=409, detail="Invoice is already void")
    invoice.status = "void"
    invoice.voided_at = now_utc()
    invoice.void_reason = reason_text
    invoice.updated_at = now_utc()
    log_billing_audit(db, entity_type="invoice", entity_id=invoice.id, action="void", actor=user, details=reason_text)
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return _invoice_to_out(invoice)


@router.post("/invoices/{invoice_id}/duplicate", response_model=BillingInvoiceDocumentOut, status_code=status.HTTP_201_CREATED)
def duplicate_billing_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_billing_manage),
):
    source = _get_invoice_or_404(db, invoice_id)
    clone = Invoice(
        billing_customer_id=source.billing_customer_id,
        subscription_id=source.subscription_id,
        status="draft",
        issue_date=date.today(),
        due_date=source.due_date,
        number=f"DRAFT-{uuid.uuid4().hex[:12].upper()}",
        currency_code=source.currency_code,
        exchange_rate=source.exchange_rate,
        tax_type=source.tax_type,
        place_of_supply=source.place_of_supply,
        gst_treatment=source.gst_treatment,
        is_tax_inclusive=source.is_tax_inclusive,
        notes=source.notes,
        subtotal=source.subtotal,
        discount_total=source.discount_total,
        tax=source.tax,
        total=source.total,
    )
    for item in sorted(source.items, key=lambda x: (x.sort_order or 0, x.id or 0)):
        clone.items.append(
            BillingInvoiceItem(
                description=item.description,
                hsn_sac=item.hsn_sac,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_amount=item.discount_amount,
                tax_rate=item.tax_rate,
                tax_amount=item.tax_amount,
                line_total=item.line_total,
                sort_order=item.sort_order,
            )
        )
    for tax in source.tax_lines:
        clone.tax_lines.append(
            BillingInvoiceTax(
                item_id=None,
                tax_name=tax.tax_name,
                tax_type=tax.tax_type,
                rate=tax.rate,
                taxable_amount=tax.taxable_amount,
                tax_amount=tax.tax_amount,
            )
        )
    db.add(clone)
    db.flush()
    log_billing_audit(
        db,
        entity_type="invoice",
        entity_id=clone.id,
        action="duplicate",
        actor=user,
        old_values={"source_invoice_id": source.id},
    )
    db.commit()
    db.refresh(clone)
    return _invoice_to_out(clone)


def _invoice_download_response(db: Session, invoice_id: int) -> Response:
    invoice = _get_invoice_or_404(db, invoice_id)
    company = _get_or_create_company_settings(db)
    html = _render_invoice_html(invoice, company)
    raw_label = invoice.number if invoice.number and not invoice.number.startswith("DRAFT-") else f"draft-{invoice.id}"
    filename = f"{raw_label.replace('/', '-')}.html"
    return Response(
        content=html,
        media_type="text/html",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.get("/invoices/{invoice_id}/download")
def download_billing_invoice(
    invoice_id: int,
    format: str = Query(default="html"),
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    return _invoice_download_response(db, invoice_id)


@router.get("/invoices/{invoice_id}/pdf")
def pdf_billing_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    return _invoice_download_response(db, invoice_id)
