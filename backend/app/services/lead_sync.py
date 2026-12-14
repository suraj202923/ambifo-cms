from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models.crm import Customer, Lead


def now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_email(email: str | None) -> str:
    return (email or "").strip().lower()


def _clean_hint(value: object) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def context_hint(context: dict | None, *keys: str) -> str | None:
    for key in keys:
        value = _clean_hint(context.get(key) if context else None)
        if value:
            return value
    return None


def _lead_name_from_email(email: str) -> str:
    local = email.split("@", 1)[0]
    cleaned = re.sub(r"[._\-+]+", " ", local).strip()
    return cleaned.title() or email


def find_customer_by_email(db: Session, email: str | None) -> Customer | None:
    norm = _normalize_email(email)
    if not norm:
        return None
    return db.query(Customer).filter(func.lower(Customer.email) == norm).first()


def ensure_lead_for_recipient(
    db: Session,
    *,
    email: str | None,
    customer: Customer | None = None,
    source: str = "email",
    name_hint: str | None = None,
    company_hint: str | None = None,
    phone_hint: str | None = None,
    city_hint: str | None = None,
) -> Lead | None:
    """Ensure a Lead row exists for any emailed recipient (from bulk or other sends).

    If a matching Customer exists, sync from Customer. Otherwise create/update a minimal Lead
    from hints (or derive name from email).
    """
    norm = _normalize_email(email)
    if not norm:
        return None

    name_hint = _clean_hint(name_hint)
    company_hint = _clean_hint(company_hint)
    phone_hint = _clean_hint(phone_hint)
    city_hint = _clean_hint(city_hint)

    if customer is None:
        customer = find_customer_by_email(db, norm)

    lead = (
        db.query(Lead)
        .filter(func.lower(Lead.email) == norm)
        .order_by(Lead.id.desc())
        .first()
    )
    if lead is None:
        if customer is not None:
            lead = Lead(
                lead_name=customer.customer_name or name_hint or _lead_name_from_email(norm),
                email=norm,
                company=customer.account_name or customer.customer_name or company_hint,
                phone=customer.phone or phone_hint,
                city=customer.city or city_hint,
                source=source,
                notes=None,
                lead_status="new",
                is_active=True,
            )
        else:
            lead = Lead(
                lead_name=name_hint or _lead_name_from_email(norm),
                email=norm,
                company=company_hint,
                phone=phone_hint,
                city=city_hint,
                source=source,
                notes=None,
                lead_status="new",
                is_active=True,
            )
        db.add(lead)
        db.flush()
        return lead

    # Update/sync fields when missing or when customer provides better data
    if customer is not None:
        if customer.customer_name and (not lead.lead_name or lead.lead_name.strip() == ""):
            lead.lead_name = customer.customer_name
        if customer.account_name and not lead.company:
            lead.company = customer.account_name
        elif customer.customer_name and not lead.company:
            lead.company = customer.customer_name
        if customer.phone and not lead.phone:
            lead.phone = customer.phone
        if customer.city and not lead.city:
            lead.city = customer.city
    else:
        if name_hint and (not lead.lead_name or lead.lead_name.strip() == ""):
            lead.lead_name = name_hint
        if company_hint and not lead.company:
            lead.company = company_hint
        if phone_hint and not lead.phone:
            lead.phone = phone_hint
        if city_hint and not lead.city:
            lead.city = city_hint

    if not lead.is_active:
        lead.is_active = True
    if source and (not lead.source or lead.source.strip() == ""):
        lead.source = source
    return lead


# Backwards-compatible alias
ensure_lead_from_customer = ensure_lead_for_recipient


def touch_lead_emailed(lead: Lead | None, status: str = "sent") -> None:
    if lead is None:
        return
    lead.last_emailed_at = now()
    lead.last_email_status = status
