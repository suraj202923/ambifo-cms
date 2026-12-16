from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

ServiceStatus = Literal["active", "inactive"]
ConfigurationType = Literal["boolean", "coverage", "frequency", "conditional", "sla", "custom"]

T = TypeVar("T")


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
class PlanFeatureBase(BaseModel):
    service_id: int
    value_text: str | None = None
    value_number: float | None = None
    value_boolean: bool | None = None
    coverage: str | None = None
    frequency: str | None = None
    response_minutes: int | None = Field(default=None, ge=0)
    resolution_minutes: int | None = Field(default=None, ge=0)
    sla_percent: float | None = Field(default=None, ge=0, le=100)
    notes: str | None = None


class PlanFeatureInput(PlanFeatureBase):
    allowed_value: str | None = None


class PlanFeatureBulk(BaseModel):
    features: list[PlanFeatureInput]


class PlanFeatureOut(PlanFeatureBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plan_id: int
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
