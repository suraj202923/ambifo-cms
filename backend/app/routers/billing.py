from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models.billing import BillingCustomer, Invoice, Service, Subscription
from ..models.crm import Customer
from ..models.user import User
from ..schemas.billing import (
    BillingCustomerCreate,
    BillingCustomerOut,
    BillingCustomerUpdate,
    BillingStats,
    InvoiceCreate,
    InvoiceOut,
    InvoiceUpdate,
    ManagedCustomerOut,
    ServiceCreate,
    ServiceOut,
    ServiceUpdate,
    SubscriptionCreate,
    SubscriptionOut,
    SubscriptionUpdate,
)
from ..services.settings import get_setting

router = APIRouter(prefix="/api/billing", tags=["billing"])


def _billing_role(db: Session, user: User) -> str:
    if user.is_admin:
        return "admin"
    raw = get_setting(db, f"user.{user.id}.billing_role", "sales").strip().lower()
    return raw if raw in {"admin", "finance", "sales"} else "sales"


def require_billing_read(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> User:
    _billing_role(db, user)
    return user


def require_billing_manage(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> User:
    role = _billing_role(db, user)
    if role not in {"admin", "finance"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Billing permission required")
    return user


# ------------------------------------------------------------------ Helpers
def _next_invoice_number(db: Session) -> str:
    year = date.today().year
    seq = db.query(Invoice).count() + 1
    while True:
        candidate = f"INV-{year}-{seq:04d}"
        if not db.query(Invoice).filter(Invoice.number == candidate).first():
            return candidate
        seq += 1


def _require_billing_customer(db: Session, billing_customer_id: int) -> BillingCustomer:
    bc = db.get(BillingCustomer, billing_customer_id)
    if not bc:
        raise HTTPException(status_code=404, detail="Billing customer not found")
    return bc


def _require_service(db: Session, service_id: int) -> Service:
    svc = db.get(Service, service_id)
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    return svc


def _validate_subscription_link(
    db: Session, billing_customer_id: int, subscription_id: int | None
) -> None:
    if subscription_id is None:
        return
    sub = db.get(Subscription, subscription_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    if sub.billing_customer_id != billing_customer_id:
        raise HTTPException(
            status_code=400,
            detail="Subscription does not belong to the selected billing customer",
        )


# ------------------------------------------------------------------ Stats
@router.get("/stats", response_model=BillingStats)
def billing_stats(
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    outstanding = (
        db.query(func.coalesce(func.sum(Invoice.total), 0.0))
        .filter(Invoice.status.in_(["sent", "overdue"]))
        .scalar()
        or 0.0
    )
    paid = (
        db.query(func.coalesce(func.sum(Invoice.total), 0.0))
        .filter(Invoice.status == "paid")
        .scalar()
        or 0.0
    )
    return BillingStats(
        billing_customers=db.query(BillingCustomer).count(),
        services=db.query(Service).count(),
        active_subscriptions=db.query(Subscription)
        .filter(Subscription.status == "active")
        .count(),
        invoices=db.query(Invoice).count(),
        outstanding_total=round(float(outstanding), 2),
        paid_total=round(float(paid), 2),
    )


# ------------------------------------------------------------------ Billing customers
@router.get("/customers", response_model=list[BillingCustomerOut])
def list_billing_customers(
    search: str | None = Query(default=None),
    limit: int = Query(default=500, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    q = db.query(BillingCustomer).join(Customer, BillingCustomer.customer_id == Customer.id)
    if search:
        like = f"%{search}%"
        q = q.filter(
            or_(
                BillingCustomer.company_name.ilike(like),
                BillingCustomer.trading_name.ilike(like),
                BillingCustomer.billing_contact_name.ilike(like),
                BillingCustomer.billing_email.ilike(like),
                BillingCustomer.tax_id.ilike(like),
                BillingCustomer.registration_number.ilike(like),
                BillingCustomer.invoice_prefix.ilike(like),
                Customer.customer_name.ilike(like),
                Customer.email.ilike(like),
            )
        )
    return (
        q.order_by(BillingCustomer.company_name.asc().nullslast(), BillingCustomer.id.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )


@router.get("/customers/available")
def available_customers(
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    linked = {row[0] for row in db.query(BillingCustomer.customer_id).all()}
    q = db.query(Customer).order_by(Customer.customer_name.asc())
    if linked:
        q = q.filter(Customer.id.notin_(linked))
    return [
        {"id": c.id, "customer_name": c.customer_name, "email": c.email}
        for c in q.limit(1000).all()
    ]


@router.get("/managed-customers", response_model=list[ManagedCustomerOut])
def managed_customers(
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    rows = (
        db.query(Customer, BillingCustomer.id)
        .outerjoin(BillingCustomer, BillingCustomer.customer_id == Customer.id)
        .filter(Customer.manage_services.is_(True))
        .order_by(Customer.customer_name.asc())
        .all()
    )
    return [
        ManagedCustomerOut(
            id=customer.id,
            customer_name=customer.customer_name,
            account_name=customer.account_name,
            email=customer.email,
            phone=customer.phone,
            city=customer.city,
            distributor=customer.distributor,
            account_manager_name=customer.account_manager_name,
            account_manager_email=customer.account_manager_email,
            billing_customer_id=billing_id,
        )
        for customer, billing_id in rows
    ]


@router.post(
    "/customers", response_model=BillingCustomerOut, status_code=status.HTTP_201_CREATED
)
def create_billing_customer(
    payload: BillingCustomerCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    customer = db.get(Customer, payload.customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    existing = (
        db.query(BillingCustomer)
        .filter(BillingCustomer.customer_id == payload.customer_id)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail="A billing profile already exists for this customer",
        )
    bc = BillingCustomer(**payload.model_dump())
    db.add(bc)
    db.commit()
    db.refresh(bc)
    return bc


@router.get("/customers/by-customer/{customer_id}", response_model=BillingCustomerOut)
def get_billing_customer_for_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    bc = (
        db.query(BillingCustomer)
        .filter(BillingCustomer.customer_id == customer_id)
        .first()
    )
    if not bc:
        raise HTTPException(status_code=404, detail="Billing profile not found")
    return bc


@router.get("/customers/{billing_id}", response_model=BillingCustomerOut)
def get_billing_customer(
    billing_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    return _require_billing_customer(db, billing_id)


@router.put("/customers/{billing_id}", response_model=BillingCustomerOut)
def update_billing_customer(
    billing_id: int,
    payload: BillingCustomerUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    bc = _require_billing_customer(db, billing_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(bc, field, value)
    db.commit()
    db.refresh(bc)
    return bc


@router.delete("/customers/{billing_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_billing_customer(
    billing_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    bc = _require_billing_customer(db, billing_id)
    db.delete(bc)
    db.commit()


# ------------------------------------------------------------------ Services
@router.get("/services", response_model=list[ServiceOut])
def list_services(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    q = db.query(Service)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Service.name.ilike(like), Service.description.ilike(like)))
    if category:
        q = q.filter(Service.category == category)
    if active_only:
        q = q.filter(Service.is_active.is_(True))
    return q.order_by(Service.name.asc()).all()


@router.post("/services", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
def create_service(
    payload: ServiceCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    if db.query(Service).filter(Service.name == payload.name).first():
        raise HTTPException(status_code=409, detail="A service with this name already exists")
    svc = Service(**payload.model_dump())
    db.add(svc)
    db.commit()
    db.refresh(svc)
    return svc


@router.get("/services/{service_id}", response_model=ServiceOut)
def get_service(
    service_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    return _require_service(db, service_id)


@router.put("/services/{service_id}", response_model=ServiceOut)
def update_service(
    service_id: int,
    payload: ServiceUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    svc = _require_service(db, service_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] != svc.name:
        clash = db.query(Service).filter(Service.name == data["name"]).first()
        if clash:
            raise HTTPException(
                status_code=409, detail="A service with this name already exists"
            )
    for field, value in data.items():
        setattr(svc, field, value)
    db.commit()
    db.refresh(svc)
    return svc


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(
    service_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    svc = _require_service(db, service_id)
    if db.query(Subscription).filter(Subscription.service_id == service_id).first():
        raise HTTPException(
            status_code=409,
            detail="Service is used by subscriptions and cannot be deleted",
        )
    db.delete(svc)
    db.commit()


# ------------------------------------------------------------------ Subscriptions
@router.get("/subscriptions", response_model=list[SubscriptionOut])
def list_subscriptions(
    billing_customer_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    q = db.query(Subscription)
    if billing_customer_id is not None:
        q = q.filter(Subscription.billing_customer_id == billing_customer_id)
    if status_filter:
        q = q.filter(Subscription.status == status_filter)
    return q.order_by(Subscription.created_at.desc()).all()


@router.post(
    "/subscriptions", response_model=SubscriptionOut, status_code=status.HTTP_201_CREATED
)
def create_subscription(
    payload: SubscriptionCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    _require_billing_customer(db, payload.billing_customer_id)
    svc = _require_service(db, payload.service_id)
    data = payload.model_dump()
    if data["unit_price"] is None:
        data["unit_price"] = svc.unit_price
    sub = Subscription(**data)
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


@router.get("/subscriptions/{subscription_id}", response_model=SubscriptionOut)
def get_subscription(
    subscription_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    sub = db.get(Subscription, subscription_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return sub


@router.put("/subscriptions/{subscription_id}", response_model=SubscriptionOut)
def update_subscription(
    subscription_id: int,
    payload: SubscriptionUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    sub = db.get(Subscription, subscription_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    data = payload.model_dump(exclude_unset=True)
    if "billing_customer_id" in data:
        _require_billing_customer(db, data["billing_customer_id"])
    if "service_id" in data:
        _require_service(db, data["service_id"])
    for field, value in data.items():
        setattr(sub, field, value)
    db.commit()
    db.refresh(sub)
    return sub


@router.delete("/subscriptions/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subscription(
    subscription_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    sub = db.get(Subscription, subscription_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    db.delete(sub)
    db.commit()


# ------------------------------------------------------------------ Invoices
@router.get("/invoices", response_model=list[InvoiceOut])
def list_invoices(
    billing_customer_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    q = db.query(Invoice)
    if billing_customer_id is not None:
        q = q.filter(Invoice.billing_customer_id == billing_customer_id)
    if status_filter:
        q = q.filter(Invoice.status == status_filter)
    return q.order_by(Invoice.created_at.desc()).all()


@router.post("/invoices", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: InvoiceCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    _require_billing_customer(db, payload.billing_customer_id)
    _validate_subscription_link(db, payload.billing_customer_id, payload.subscription_id)
    data = payload.model_dump()
    if not data.get("number"):
        data["number"] = _next_invoice_number(db)
    elif db.query(Invoice).filter(Invoice.number == data["number"]).first():
        raise HTTPException(status_code=409, detail="Invoice number already exists")
    if data.get("issue_date") is None:
        data["issue_date"] = date.today()
    subtotal = float(data.get("subtotal") or 0)
    tax = float(data.get("tax") or 0)
    data["subtotal"] = subtotal
    data["tax"] = tax
    data["total"] = (
        float(data["total"]) if data.get("total") is not None else round(subtotal + tax, 2)
    )
    inv = Invoice(**data)
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return inv


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_read),
):
    inv = db.get(Invoice, invoice_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return inv


@router.put("/invoices/{invoice_id}", response_model=InvoiceOut)
def update_invoice(
    invoice_id: int,
    payload: InvoiceUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    inv = db.get(Invoice, invoice_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    data = payload.model_dump(exclude_unset=True)
    if "number" in data:
        if not data["number"]:
            data.pop("number")
        else:
            clash = (
                db.query(Invoice)
                .filter(Invoice.number == data["number"], Invoice.id != invoice_id)
                .first()
            )
            if clash:
                raise HTTPException(status_code=409, detail="Invoice number already exists")
    if "billing_customer_id" in data:
        _require_billing_customer(db, data["billing_customer_id"])
    if "subscription_id" in data:
        target_bc = data.get("billing_customer_id", inv.billing_customer_id)
        _validate_subscription_link(db, target_bc, data["subscription_id"])
    if ("subtotal" in data or "tax" in data) and "total" not in data:
        new_subtotal = data.get("subtotal", inv.subtotal)
        new_tax = data.get("tax", inv.tax)
        data["total"] = round(float(new_subtotal) + float(new_tax), 2)
    for field, value in data.items():
        setattr(inv, field, value)
    db.commit()
    db.refresh(inv)
    return inv


@router.delete("/invoices/{invoice_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_billing_manage),
):
    inv = db.get(Invoice, invoice_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    db.delete(inv)
    db.commit()
