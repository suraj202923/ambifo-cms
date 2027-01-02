from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base
from .mixins import IDMixin, TimestampMixin

if TYPE_CHECKING:
    from .billing_documents import BillingInvoiceItem, BillingInvoiceTax
    from .crm import Customer


class BillingCustomer(IDMixin, TimestampMixin, Base):
    """Billing profile attached to an existing Opportunity/Customer."""

    __tablename__ = "billing_customers"

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    billing_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    billing_phone: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address_line1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    country: Mapped[str | None] = mapped_column(String(120), nullable=True)
    tax_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    gst_treatment: Mapped[str | None] = mapped_column(String(80), nullable=True)
    place_of_supply: Mapped[str | None] = mapped_column(String(120), nullable=True)
    pan: Mapped[str | None] = mapped_column(String(20), nullable=True)
    tax_preference: Mapped[str | None] = mapped_column(String(80), nullable=True)
    trading_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(120), nullable=True)
    billing_contact_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    billing_cc_emails: Mapped[str | None] = mapped_column(Text, nullable=True)
    account_manager_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    account_manager_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), default="active", nullable=False, index=True
    )
    onboarded_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    payment_terms: Mapped[str] = mapped_column(String(80), default="Net 30", nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    payment_method: Mapped[str] = mapped_column(
        String(40), default="bank_transfer", nullable=False
    )
    po_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    po_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    billing_cycle: Mapped[str] = mapped_column(String(30), default="monthly", nullable=False)
    tax_rate: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    credit_limit: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    invoice_prefix: Mapped[str | None] = mapped_column(String(40), nullable=True)
    invoice_delivery: Mapped[str] = mapped_column(
        String(30), default="email", nullable=False
    )
    invoice_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    contract_reference: Mapped[str | None] = mapped_column(String(160), nullable=True)
    contract_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    contract_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    customer: Mapped["Customer"] = relationship("Customer")
    subscriptions: Mapped[list["Subscription"]] = relationship(
        back_populates="billing_customer", cascade="all, delete-orphan"
    )
    invoices: Mapped[list["Invoice"]] = relationship(
        back_populates="billing_customer", cascade="all, delete-orphan"
    )

    @property
    def customer_name(self) -> str | None:
        return self.customer.customer_name if self.customer else None

    @property
    def customer_email(self) -> str | None:
        return self.customer.email if self.customer else None


class Service(IDMixin, TimestampMixin, Base):
    """Catalog of services / plans that can be sold to customers."""

    __tablename__ = "services"

    name: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    unit_price: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    billing_interval: Mapped[str] = mapped_column(
        String(30), default="monthly", nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Subscription(IDMixin, TimestampMixin, Base):
    """A service subscribed by a billing customer."""

    __tablename__ = "subscriptions"

    billing_customer_id: Mapped[int] = mapped_column(
        ForeignKey("billing_customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    service_id: Mapped[int] = mapped_column(
        ForeignKey("services.id"), index=True, nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    billing_customer: Mapped["BillingCustomer"] = relationship(back_populates="subscriptions")
    service: Mapped["Service"] = relationship("Service")

    @property
    def service_name(self) -> str | None:
        return self.service.name if self.service else None

    @property
    def billing_customer_name(self) -> str | None:
        bc = self.billing_customer
        if not bc:
            return None
        return bc.company_name or bc.customer_name


class Invoice(IDMixin, TimestampMixin, Base):
    """An invoice issued to a billing customer."""

    __tablename__ = "invoices"

    number: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    billing_customer_id: Mapped[int] = mapped_column(
        ForeignKey("billing_customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subscription_id: Mapped[int | None] = mapped_column(
        ForeignKey("subscriptions.id", ondelete="SET NULL"), index=True, nullable=True
    )
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    subtotal: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    tax: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    total: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    currency_code: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("1"), nullable=False)
    tax_type: Mapped[str] = mapped_column(String(30), default="intra_state", nullable=False)
    place_of_supply: Mapped[str | None] = mapped_column(String(120), nullable=True)
    gst_treatment: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_tax_inclusive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    discount_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"), nullable=False)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    void_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    billing_customer: Mapped["BillingCustomer"] = relationship(back_populates="invoices")
    subscription: Mapped["Subscription | None"] = relationship("Subscription")
    items: Mapped[list["BillingInvoiceItem"]] = relationship(back_populates="invoice", cascade="all, delete-orphan")
    tax_lines: Mapped[list["BillingInvoiceTax"]] = relationship(back_populates="invoice", cascade="all, delete-orphan")

    @property
    def billing_customer_name(self) -> str | None:
        bc = self.billing_customer
        if not bc:
            return None
        return bc.company_name or bc.customer_name

    @property
    def subscription_label(self) -> str | None:
        if self.subscription and self.subscription.service:
            return self.subscription.service.name
        return None
