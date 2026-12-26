from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

ServiceStatus = Literal["active", "inactive"]
ConfigurationType = Literal["boolean", "coverage", "frequency", "conditional", "sla", "custom"]
IncidentStatus = Literal["open", "investigating", "waiting_customer", "resolved", "closed"]
ChangeStatus = Literal[
    "draft", "pending_approval", "approved", "scheduled",
    "in_progress", "completed", "rejected", "cancelled",
]
ApprovalStatus = Literal["pending", "approved", "rejected", "not_required"]
RiskLevel = Literal["low", "medium", "high"]

T = TypeVar("T")


class StatusUpdate(BaseModel):
    status: ServiceStatus


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


# ------------------------------------------------------------------ Categories
class ServiceCategoryBase(BaseModel):
    name: str
    code: str
    description: str | None = None
    display_order: int = Field(default=0, ge=0)
    status: ServiceStatus = "active"


class ServiceCategoryCreate(ServiceCategoryBase):
    pass


class ServiceCategoryUpdate(BaseModel):
    name: str | None = None
    code: str | None = None
    description: str | None = None
    display_order: int | None = Field(default=None, ge=0)
    status: ServiceStatus | None = None


class ServiceCategoryOut(ServiceCategoryBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------ Service catalog
class AllowedValueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    value: str
    label: str | None = None
    sort_order: int


class AllowedValueCreate(BaseModel):
    value: str = Field(min_length=1)
    label: str | None = None
    sort_order: int = Field(default=0, ge=0)


class AllowedValueUpdate(BaseModel):
    value: str | None = Field(default=None, min_length=1)
    label: str | None = None
    sort_order: int | None = Field(default=None, ge=0)


class ManagedServiceBase(BaseModel):
    category_id: int
    code: str
    name: str
    description: str | None = None
    service_type: str = "managed"
    configuration_type: ConfigurationType = "custom"
    coverage: str | None = None
    frequency: str | None = None
    default_value_text: str | None = None
    default_value_number: float | None = None
    unit: str | None = None
    status: ServiceStatus = "active"
    sort_order: int = Field(default=0, ge=0)


class ManagedServiceCreate(ManagedServiceBase):
    allowed_values: list[str] = []


class ManagedServiceUpdate(BaseModel):
    category_id: int | None = None
    code: str | None = None
    name: str | None = None
    description: str | None = None
    service_type: str | None = None
    configuration_type: ConfigurationType | None = None
    coverage: str | None = None
    frequency: str | None = None
    default_value_text: str | None = None
    default_value_number: float | None = None
    unit: str | None = None
    status: ServiceStatus | None = None
    sort_order: int | None = Field(default=None, ge=0)
    allowed_values: list[str] | None = None


class ManagedServiceOut(ManagedServiceBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_name: str | None = None
    allowed_value_values: list[str] = []
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------ Plans
class ServicePlanBase(BaseModel):
    plan_key: str
    name: str
    description: str | None = None
    price_amount: float = Field(default=0, ge=0)
    price_period: str = "monthly"
    currency: str = "USD"
    status: ServiceStatus = "active"


class ServicePlanCreate(ServicePlanBase):
    pass


class PlanVersionCreate(BaseModel):
    description: str | None = None
    price_amount: float | None = Field(default=None, ge=0)
    price_period: str | None = None
    currency: str | None = None
    copy_features: bool = True


class ServicePlanUpdate(BaseModel):
    plan_key: str | None = None
    name: str | None = None
    description: str | None = None
    price_amount: float | None = Field(default=None, ge=0)
    price_period: str | None = None
    currency: str | None = None
    status: ServiceStatus | None = None


class ServicePlanOut(ServicePlanBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: int
    is_current: bool
    feature_count: int = 0
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------ Plan features
class PlanFeatureValues(BaseModel):
    value_text: str | None = None
    value_number: float | None = None
    value_boolean: bool | None = None
    coverage: str | None = None
    frequency: str | None = None
    response_minutes: int | None = Field(default=None, ge=0)
    resolution_minutes: int | None = Field(default=None, ge=0)
    sla_percent: float | None = Field(default=None, ge=0, le=100)
    notes: str | None = None


class PlanFeatureValueInput(PlanFeatureValues):
    allowed_value: str | None = None


class PlanFeatureInput(PlanFeatureValueInput):
    service_id: int


class PlanFeatureBulk(BaseModel):
    features: list[PlanFeatureInput]


class PlanFeatureOut(PlanFeatureValues):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plan_id: int
    service_id: int
    service_code: str | None = None
    service_name: str | None = None
    category_name: str | None = None
    configuration_type: str | None = None
    allowed_value_label: str | None = None
    display_value: str | None = None
    updated_at: datetime


# ------------------------------------------------------------------ Comparison
class ComparisonValue(BaseModel):
    plan_key: str
    plan_name: str
    value: str | None
    feature_id: int | None = None


class ComparisonRow(BaseModel):
    service_id: int
    service_code: str
    service_name: str
    configuration_type: str
    values: list[ComparisonValue]


class ComparisonGroup(BaseModel):
    category_id: int
    category_name: str
    display_order: int
    rows: list[ComparisonRow]


class ComparisonOut(BaseModel):
    plans: list[ServicePlanOut]
    groups: list[ComparisonGroup]


# ------------------------------------------------------------------ Audit
class ServiceAuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_type: str
    entity_id: int
    action: str
    changed_by: str | None = None
    changes_summary: str | None = None
    created_at: datetime


# ------------------------------------------------------------------ SLA
SlaScope = Literal["general_incident", "package_incident", "change_request"]


class SlaProfileBase(BaseModel):
    code: str
    name: str
    scope: SlaScope
    description: str | None = None
    status: ServiceStatus = "active"


class SlaProfileCreate(SlaProfileBase):
    pass


class SlaProfileUpdate(BaseModel):
    code: str | None = None
    name: str | None = None
    scope: SlaScope | None = None
    description: str | None = None
    status: ServiceStatus | None = None


class SlaProfileOut(SlaProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    rules_count: int = 0
    created_at: datetime
    updated_at: datetime


class SlaRuleBase(BaseModel):
    plan_id: int | None = None
    priority_code: str
    priority_label: str | None = None
    response_value: str | None = None
    response_unit: str | None = "minutes"
    resolution_value: str | None = None
    resolution_unit: str | None = "minutes"
    sort_order: int = Field(default=0, ge=0)


class SlaRuleCreate(SlaRuleBase):
    pass


class SlaRuleUpdate(BaseModel):
    plan_id: int | None = None
    priority_code: str | None = None
    priority_label: str | None = None
    response_value: str | None = None
    response_unit: str | None = None
    resolution_value: str | None = None
    resolution_unit: str | None = None
    sort_order: int | None = Field(default=None, ge=0)


class SlaRuleOut(SlaRuleBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    profile_id: int
    plan_name: str | None = None
    display_response: str | None = None
    display_resolution: str | None = None
    created_at: datetime
    updated_at: datetime


class ChangeSlaRuleBase(BaseModel):
    change_type: str
    approval_body: str | None = None
    resolution_value: str | None = None
    resolution_unit: str | None = "days"
    sort_order: int = Field(default=0, ge=0)


class ChangeSlaRuleCreate(ChangeSlaRuleBase):
    pass


class ChangeSlaRuleUpdate(BaseModel):
    change_type: str | None = None
    approval_body: str | None = None
    resolution_value: str | None = None
    resolution_unit: str | None = None
    sort_order: int | None = Field(default=None, ge=0)


class ChangeSlaRuleOut(ChangeSlaRuleBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    profile_id: int
    display_resolution: str | None = None
    created_at: datetime
    updated_at: datetime


class ServiceIncidentBase(BaseModel):
    customer_id: int
    service_id: int | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    category: str | None = None
    priority_code: str = "P3"
    priority_label: str | None = None
    status: IncidentStatus = "open"
    reported_by: str | None = None
    assigned_to: str | None = None
    reported_at: datetime | None = None
    response_at: datetime | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    root_cause: str | None = None
    resolution_notes: str | None = None
    notes: str | None = None


class ServiceIncidentCreate(ServiceIncidentBase):
    pass


class ServiceIncidentUpdate(BaseModel):
    customer_id: int | None = None
    service_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category: str | None = None
    priority_code: str | None = None
    priority_label: str | None = None
    status: IncidentStatus | None = None
    reported_by: str | None = None
    assigned_to: str | None = None
    reported_at: datetime | None = None
    response_at: datetime | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    root_cause: str | None = None
    resolution_notes: str | None = None
    notes: str | None = None


class ServiceIncidentOut(ServiceIncidentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_number: str
    customer_name: str | None = None
    service_name: str | None = None
    response_due_at: datetime | None = None
    resolution_due_at: datetime | None = None
    response_sla_met: bool | None = None
    resolution_sla_met: bool | None = None
    sla_profile_code: str | None = None
    response_target_label: str | None = None
    resolution_target_label: str | None = None
    created_at: datetime
    updated_at: datetime


class ServiceChangeBase(BaseModel):
    customer_id: int
    service_id: int | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    change_type: str = "Standard"
    status: ChangeStatus = "draft"
    risk_level: RiskLevel | None = None
    requested_by: str | None = None
    assigned_to: str | None = None
    approval_status: ApprovalStatus = "pending"
    approved_by: str | None = None
    approved_at: datetime | None = None
    requested_at: datetime | None = None
    scheduled_at: datetime | None = None
    completed_at: datetime | None = None
    implementation_plan: str | None = None
    rollback_plan: str | None = None
    notes: str | None = None


class ServiceChangeCreate(ServiceChangeBase):
    pass


class ServiceChangeUpdate(BaseModel):
    customer_id: int | None = None
    service_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    change_type: str | None = None
    status: ChangeStatus | None = None
    risk_level: RiskLevel | None = None
    requested_by: str | None = None
    assigned_to: str | None = None
    approval_status: ApprovalStatus | None = None
    approved_by: str | None = None
    approved_at: datetime | None = None
    requested_at: datetime | None = None
    scheduled_at: datetime | None = None
    completed_at: datetime | None = None
    implementation_plan: str | None = None
    rollback_plan: str | None = None
    notes: str | None = None


class ServiceChangeOut(ServiceChangeBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    change_number: str
    customer_name: str | None = None
    service_name: str | None = None
    approval_body: str | None = None
    due_at: datetime | None = None
    resolution_target_label: str | None = None
    created_at: datetime
    updated_at: datetime
