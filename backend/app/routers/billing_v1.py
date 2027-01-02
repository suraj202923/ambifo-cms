"""Billing foundation: company settings, currency, exchange rates, permissions, audit.

Phase 1 foundation only. Existing /api/billing endpoints remain compatibility layer.
"""

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models.billing_foundation import (
    BillingAuditLog,
    BillingCompanySetting,
    BillingCurrency,
    BillingExchangeRate,
)
from ..models.user import User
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
