from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr


# ------------------------------------------------------------------ Billing customer
class BillingCustomerBase(BaseModel):
    customer_id: int
    company_name: str | None = None
    billing_email: EmailStr | None = None
    billing_phone: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    tax_id: str | None = None
    payment_terms: str = "Net 30"
    currency: str = "USD"
    po_required: bool = False
    notes: str | None = None


class BillingCustomerCreate(BillingCustomerBase):
    pass


class BillingCustomerUpdate(BaseModel):
    company_name: str | None = None
    billing_email: EmailStr | None = None
    billing_phone: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    tax_id: str | None = None
    payment_terms: str | None = None
    currency: str | None = None
    po_required: bool | None = None
    notes: str | None = None


class BillingCustomerOut(BillingCustomerBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str | None = None
    customer_email: str | None = None
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------ Service catalog
class ServiceBase(BaseModel):
    name: str
    description: str | None = None
    category: str | None = None
    unit_price: float = 0
    billing_interval: str = "monthly"
    is_active: bool = True


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    category: str | None = None
    unit_price: float | None = None
    billing_interval: str | None = None
    is_active: bool | None = None


class ServiceOut(ServiceBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------ Subscriptions
class SubscriptionBase(BaseModel):
    billing_customer_id: int
    service_id: int
    quantity: int = 1
    unit_price: float | None = None
    status: str = "active"
    start_date: date | None = None
    end_date: date | None = None
    notes: str | None = None


class SubscriptionCreate(SubscriptionBase):
    pass


class SubscriptionUpdate(BaseModel):
    billing_customer_id: int | None = None
    service_id: int | None = None
    quantity: int | None = None
    unit_price: float | None = None
    status: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    notes: str | None = None


class SubscriptionOut(SubscriptionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_name: str | None = None
    billing_customer_name: str | None = None
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------ Invoices
class InvoiceBase(BaseModel):
    number: str | None = None
    billing_customer_id: int
    subscription_id: int | None = None
    issue_date: date | None = None
    due_date: date | None = None
    subtotal: float = 0
    tax: float = 0
    total: float | None = None
    status: str = "draft"
    notes: str | None = None


class InvoiceCreate(InvoiceBase):
    pass


class InvoiceUpdate(BaseModel):
    number: str | None = None
    billing_customer_id: int | None = None
    subscription_id: int | None = None
    issue_date: date | None = None
    due_date: date | None = None
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    status: str | None = None
    notes: str | None = None


class InvoiceOut(InvoiceBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    billing_customer_name: str | None = None
    subscription_label: str | None = None
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------ Managed customers
class ManagedCustomerOut(BaseModel):
    id: int
    customer_name: str
    account_name: str | None = None
    email: str | None = None
    phone: str | None = None
    city: str | None = None
    distributor: str | None = None
    account_manager_name: str | None = None
    account_manager_email: str | None = None
    billing_customer_id: int | None = None


# ------------------------------------------------------------------ Stats
class BillingStats(BaseModel):
    billing_customers: int
    services: int
    active_subscriptions: int
    invoices: int
    outstanding_total: float
    paid_total: float
