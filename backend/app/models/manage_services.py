from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base
from .mixins import IDMixin, TimestampMixin

if TYPE_CHECKING:
    from .crm import Customer


class ServiceCategory(IDMixin, TimestampMixin, Base):
    __tablename__ = "service_categories"

    name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)

    services: Mapped[list["ManagedService"]] = relationship(
        back_populates="category", cascade="all, delete-orphan"
    )


class ManagedService(IDMixin, TimestampMixin, Base):
    __tablename__ = "managed_services"

    category_id: Mapped[int] = mapped_column(
        ForeignKey("service_categories.id", ondelete="CASCADE"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    service_type: Mapped[str] = mapped_column(String(60), default="managed", nullable=False)
    configuration_type: Mapped[str] = mapped_column(
        String(30), default="custom", nullable=False, index=True
    )
    coverage: Mapped[str | None] = mapped_column(String(20), nullable=True)
    frequency: Mapped[str | None] = mapped_column(String(30), nullable=True)
    default_value_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    default_value_number: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    category: Mapped["ServiceCategory"] = relationship(back_populates="services")
    allowed_values: Mapped[list["ServiceAllowedValue"]] = relationship(
        back_populates="service", cascade="all, delete-orphan"
    )

    @property
    def category_name(self) -> str | None:
        return self.category.name if self.category else None

    @property
    def allowed_value_values(self) -> list[str]:
        return [value.value for value in self.allowed_values]


class ServiceAllowedValue(IDMixin, TimestampMixin, Base):
    __tablename__ = "service_allowed_values"
    __table_args__ = (UniqueConstraint("service_id", "value", name="uq_service_allowed_value"),)

    service_id: Mapped[int] = mapped_column(
        ForeignKey("managed_services.id", ondelete="CASCADE"), index=True, nullable=False
    )
    value: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    service: Mapped["ManagedService"] = relationship(back_populates="allowed_values")


class ServicePlan(IDMixin, TimestampMixin, Base):
    __tablename__ = "service_plans"
    __table_args__ = (UniqueConstraint("plan_key", "version", name="uq_plan_key_version"),)

    plan_key: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    price_amount: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    price_period: Mapped[str] = mapped_column(String(30), default="monthly", nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)

    features: Mapped[list["PlanServiceFeature"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )

    @property
    def feature_count(self) -> int:
        return len(self.features)


class PlanServiceFeature(IDMixin, TimestampMixin, Base):
    __tablename__ = "plan_service_features"
    __table_args__ = (UniqueConstraint("plan_id", "service_id", name="uq_plan_service"),)

    plan_id: Mapped[int] = mapped_column(
        ForeignKey("service_plans.id", ondelete="CASCADE"), index=True, nullable=False
    )
    service_id: Mapped[int] = mapped_column(
        ForeignKey("managed_services.id", ondelete="CASCADE"), index=True, nullable=False
    )
    value_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    value_number: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_boolean: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    allowed_value_id: Mapped[int | None] = mapped_column(
        ForeignKey("service_allowed_values.id", ondelete="SET NULL"), nullable=True
    )
    coverage: Mapped[str | None] = mapped_column(String(20), nullable=True)
    frequency: Mapped[str | None] = mapped_column(String(30), nullable=True)
    response_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resolution_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sla_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    plan: Mapped["ServicePlan"] = relationship(back_populates="features")
    service: Mapped["ManagedService"] = relationship()
    allowed_value: Mapped["ServiceAllowedValue | None"] = relationship()

    @property
    def service_code(self) -> str | None:
        return self.service.code if self.service else None

    @property
    def service_name(self) -> str | None:
        return self.service.name if self.service else None

    @property
    def category_name(self) -> str | None:
        return self.service.category_name if self.service else None

    @property
    def configuration_type(self) -> str | None:
        return self.service.configuration_type if self.service else None

    @property
    def allowed_value_label(self) -> str | None:
        if not self.allowed_value:
            return None
        return self.allowed_value.label or self.allowed_value.value

    @property
    def display_value(self) -> str | None:
        if self.value_text:
            return self.value_text
        if self.allowed_value:
            return self.allowed_value.label or self.allowed_value.value
        if self.coverage:
            return self.coverage
        if self.frequency:
            return self.frequency
        if self.sla_percent is not None:
            return f"{self.sla_percent:g}%"
        if self.value_number is not None:
            return f"{self.value_number:g}"
        if self.value_boolean is not None:
            return "Yes" if self.value_boolean else "No"
        return None


class ServiceAuditLog(IDMixin, TimestampMixin, Base):
    __tablename__ = "service_audit_logs"

    entity_type: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    changed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    changes_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    before_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    after_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class SlaProfile(IDMixin, TimestampMixin, Base):
    __tablename__ = "sla_profiles"

    code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    scope: Mapped[str] = mapped_column(String(40), default="general_incident", nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)

    rules: Mapped[list["SlaRule"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
    change_rules: Mapped[list["ChangeSlaRule"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )

    @property
    def is_active(self) -> bool:
        return self.status == "active"

    @property
    def rules_count(self) -> int:
        return len(self.rules) + len(self.change_rules)


class SlaRule(IDMixin, TimestampMixin, Base):
    __tablename__ = "sla_rules"
    __table_args__ = (
        UniqueConstraint("profile_id", "plan_id", "priority_code", name="uq_sla_profile_plan_priority"),
    )

    profile_id: Mapped[int] = mapped_column(
        ForeignKey("sla_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("service_plans.id", ondelete="CASCADE"), index=True, nullable=True
    )
    priority_code: Mapped[str] = mapped_column(String(20), nullable=False)
    priority_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    response_value: Mapped[str | None] = mapped_column(String(120), nullable=True)
    response_unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    resolution_value: Mapped[str | None] = mapped_column(String(120), nullable=True)
    resolution_unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    profile: Mapped["SlaProfile"] = relationship(back_populates="rules")
    plan: Mapped["ServicePlan | None"] = relationship()

    @property
    def plan_name(self) -> str | None:
        return self.plan.name if self.plan else None

    @property
    def display_response(self) -> str | None:
        if self.response_value is None:
            return None
        return f"{self.response_value} {self.response_unit}" if self.response_unit else self.response_value

    @property
    def display_resolution(self) -> str | None:
        if self.resolution_value is None:
            return None
        return f"{self.resolution_value} {self.resolution_unit}" if self.resolution_unit else self.resolution_value


class ChangeSlaRule(IDMixin, TimestampMixin, Base):
    __tablename__ = "change_sla_rules"
    __table_args__ = (
        UniqueConstraint("profile_id", "change_type", name="uq_change_sla_profile_type"),
    )

    profile_id: Mapped[int] = mapped_column(
        ForeignKey("sla_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    change_type: Mapped[str] = mapped_column(String(80), nullable=False)
    approval_body: Mapped[str | None] = mapped_column(String(160), nullable=True)
    resolution_value: Mapped[str | None] = mapped_column(String(120), nullable=True)
    resolution_unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    profile: Mapped["SlaProfile"] = relationship(back_populates="change_rules")

    @property
    def display_resolution(self) -> str | None:
        if self.resolution_value is None:
            return None
        return f"{self.resolution_value} {self.resolution_unit}" if self.resolution_unit else self.resolution_value


class ServiceIncident(IDMixin, TimestampMixin, Base):
    __tablename__ = "service_incidents"

    incident_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    service_id: Mapped[int | None] = mapped_column(
        ForeignKey("managed_services.id", ondelete="SET NULL"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    priority_code: Mapped[str] = mapped_column(String(20), default="P3", index=True, nullable=False)
    priority_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="open", index=True, nullable=False)
    reported_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    assigned_to: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_sla_met: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    resolution_sla_met: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    root_cause: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    sla_profile_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    customer: Mapped["Customer"] = relationship()
    service: Mapped["ManagedService | None"] = relationship()

    @property
    def customer_name(self) -> str | None:
        return self.customer.customer_name if self.customer else None

    @property
    def service_name(self) -> str | None:
        return self.service.name if self.service else None


class ServiceChangeRecord(IDMixin, TimestampMixin, Base):
    __tablename__ = "service_change_records"

    change_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    service_id: Mapped[int | None] = mapped_column(
        ForeignKey("managed_services.id", ondelete="SET NULL"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    change_type: Mapped[str] = mapped_column(String(80), default="Standard", index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="draft", index=True, nullable=False)
    risk_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    requested_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    assigned_to: Mapped[str | None] = mapped_column(String(120), nullable=True)
    approval_body: Mapped[str | None] = mapped_column(String(160), nullable=True)
    approval_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    implementation_plan: Mapped[str | None] = mapped_column(Text, nullable=True)
    rollback_plan: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    customer: Mapped["Customer"] = relationship()
    service: Mapped["ManagedService | None"] = relationship()

    @property
    def customer_name(self) -> str | None:
        return self.customer.customer_name if self.customer else None

    @property
    def service_name(self) -> str | None:
        return self.service.name if self.service else None
