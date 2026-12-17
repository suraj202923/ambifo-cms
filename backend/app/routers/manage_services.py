import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models.manage_services import (
    ChangeSlaRule,
    ManagedService,
    PlanServiceFeature,
    ServiceAllowedValue,
    ServiceAuditLog,
    ServiceCategory,
    ServicePlan,
    SlaProfile,
    SlaRule,
)
from ..models.user import User
from ..schemas.manage_services import (
    AllowedValueCreate,
    AllowedValueOut,
    AllowedValueUpdate,
    ChangeSlaRuleCreate,
    ChangeSlaRuleOut,
    ChangeSlaRuleUpdate,
    ComparisonGroup,
    ComparisonOut,
    ComparisonRow,
    ComparisonValue,
    ManagedServiceCreate,
    ManagedServiceOut,
    ManagedServiceUpdate,
    Page,
    PlanFeatureBulk,
    PlanFeatureInput,
    PlanFeatureOut,
    PlanFeatureValueInput,
    PlanVersionCreate,
    ServiceAuditLogOut,
    ServiceCategoryCreate,
    ServiceCategoryOut,
    ServiceCategoryUpdate,
    ServicePlanCreate,
    ServicePlanOut,
    ServicePlanUpdate,
    SlaProfileCreate,
    SlaProfileOut,
    SlaProfileUpdate,
    SlaRuleCreate,
    SlaRuleOut,
    SlaRuleUpdate,
    StatusUpdate,
)

router = APIRouter(prefix="/api/manage-services", tags=["manage-services"])


def _page(query, limit: int, offset: int) -> dict[str, Any]:
    total = query.count()
    return {
        "items": query.limit(limit).offset(offset).all(),
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def _get(db: Session, model, row_id: int, label: str):
    row = db.get(model, row_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
    return row


def _audit(
    db: Session,
    entity_type: str,
    entity_id: int,
    action: str,
    user: User,
    before: dict | None = None,
    after: dict | None = None,
    summary: str | None = None,
) -> None:
    db.add(
        ServiceAuditLog(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            changed_by=user.username,
            changes_summary=summary,
            before_json=json.dumps(before, default=str) if before is not None else None,
            after_json=json.dumps(after, default=str) if after is not None else None,
        )
    )


def _apply(row, payload, fields: list[str]) -> None:
    for field in fields:
        if field in payload.model_fields_set:
            setattr(row, field, getattr(payload, field))


def _snapshot(row, fields: list[str]) -> dict[str, Any]:
    return {field: getattr(row, field, None) for field in fields}


def _sync_allowed_values(db: Session, service: ManagedService, values: list[str]) -> None:
    db.query(ServiceAllowedValue).filter(ServiceAllowedValue.service_id == service.id).delete(
        synchronize_session=False
    )
    seen: set[str] = set()
    for index, value in enumerate(values):
        clean = value.strip()
        if not clean or clean in seen:
            continue
        seen.add(clean)
        db.add(
            ServiceAllowedValue(
                service_id=service.id, value=clean, label=clean, sort_order=index
            )
        )


def _delete_service(db: Session, service: ManagedService) -> None:
    db.query(PlanServiceFeature).filter(
        PlanServiceFeature.service_id == service.id
    ).delete(synchronize_session=False)
    db.query(ServiceAllowedValue).filter(
        ServiceAllowedValue.service_id == service.id
    ).delete(synchronize_session=False)
    db.delete(service)


def _feature_values(db: Session, service: ManagedService, payload: PlanFeatureInput) -> dict:
    allowed_value_id = None
    value = payload.allowed_value or payload.value_text
    if value:
        allowed = (
            db.query(ServiceAllowedValue)
            .filter(
                ServiceAllowedValue.service_id == service.id,
                ServiceAllowedValue.value == value,
            )
            .first()
        )
        if allowed:
            allowed_value_id = allowed.id
    return {
        "value_text": value,
        "value_number": payload.value_number,
        "value_boolean": payload.value_boolean,
        "allowed_value_id": allowed_value_id,
        "coverage": payload.coverage,
        "frequency": payload.frequency,
        "response_minutes": payload.response_minutes,
        "resolution_minutes": payload.resolution_minutes,
        "sla_percent": payload.sla_percent,
        "notes": payload.notes,
    }


def _upsert_feature(
    db: Session, plan: ServicePlan, payload: PlanFeatureInput
) -> PlanServiceFeature:
    service = _get(db, ManagedService, payload.service_id, "Managed service")
    feature = (
        db.query(PlanServiceFeature)
        .filter(
            PlanServiceFeature.plan_id == plan.id,
            PlanServiceFeature.service_id == service.id,
        )
        .first()
    )
    values = _feature_values(db, service, payload)
    if not feature:
        feature = PlanServiceFeature(plan_id=plan.id, service_id=service.id, **values)
        db.add(feature)
    else:
        for field, value in values.items():
            setattr(feature, field, value)
    db.flush()
    return feature


@router.get("/categories", response_model=Page[ServiceCategoryOut])
def list_categories(
    search: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    query = db.query(ServiceCategory)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(ServiceCategory.name.ilike(term), ServiceCategory.code.ilike(term))
        )
    if status_filter:
        query = query.filter(ServiceCategory.status == status_filter)
    query = query.order_by(ServiceCategory.display_order, ServiceCategory.id)
    return _page(query, limit, offset)


@router.post(
    "/categories",
    response_model=ServiceCategoryOut,
    status_code=status.HTTP_201_CREATED,
)
def create_category(
    payload: ServiceCategoryCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    if (
        db.query(ServiceCategory)
        .filter(
            or_(
                ServiceCategory.name == payload.name,
                ServiceCategory.code == payload.code,
            )
        )
        .first()
    ):
        raise HTTPException(status_code=409, detail="Category name or code already exists")
    category = ServiceCategory(**payload.model_dump())
    db.add(category)
    db.commit()
    db.refresh(category)
    _audit(db, "service_category", category.id, "created", user, after=payload.model_dump())
    db.commit()
    return category


@router.get("/categories/{category_id}", response_model=ServiceCategoryOut)
def get_category(
    category_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return _get(db, ServiceCategory, category_id, "Category")


@router.put("/categories/{category_id}", response_model=ServiceCategoryOut)
def update_category(
    category_id: int,
    payload: ServiceCategoryUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    category = _get(db, ServiceCategory, category_id, "Category")
    before = _snapshot(category, list(payload.model_fields_set))
    if "name" in payload.model_fields_set or "code" in payload.model_fields_set:
        duplicate = (
            db.query(ServiceCategory)
            .filter(
                ServiceCategory.id != category_id,
                or_(
                    ServiceCategory.name == (payload.name or category.name),
                    ServiceCategory.code == (payload.code or category.code),
                ),
            )
            .first()
        )
        if duplicate:
            raise HTTPException(status_code=409, detail="Category name or code already exists")
    _apply(category, payload, ["name", "code", "description", "display_order", "status"])
    _audit(
        db,
        "service_category",
        category.id,
        "updated",
        user,
        before=before,
        after=_snapshot(category, list(payload.model_fields_set)),
    )
    db.commit()
    db.refresh(category)
    return category


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    category = _get(db, ServiceCategory, category_id, "Category")
    before = _snapshot(category, ["id", "name", "code"])
    for service in list(category.services):
        _delete_service(db, service)
    _audit(db, "service_category", category.id, "deleted", user, before=before)
    db.delete(category)
    db.commit()


@router.patch("/categories/{category_id}/status", response_model=ServiceCategoryOut)
def set_category_status(
    category_id: int,
    payload: StatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    category = _get(db, ServiceCategory, category_id, "Category")
    category.status = payload.status
    _audit(
        db,
        "service_category",
        category.id,
        "status_changed",
        user,
        summary=f"status -> {payload.status}",
    )
    db.commit()
    db.refresh(category)
    return category


@router.get("/services", response_model=Page[ManagedServiceOut])
def list_services(
    category_id: int | None = None,
    search: str | None = None,
    configuration_type: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    query = db.query(ManagedService).options(
        selectinload(ManagedService.category),
        selectinload(ManagedService.allowed_values),
    )
    if category_id is not None:
        query = query.filter(ManagedService.category_id == category_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(ManagedService.name.ilike(term), ManagedService.code.ilike(term))
        )
    if configuration_type:
        query = query.filter(ManagedService.configuration_type == configuration_type)
    if status_filter:
        query = query.filter(ManagedService.status == status_filter)
    query = query.order_by(ManagedService.sort_order, ManagedService.id)
    return _page(query, limit, offset)


@router.post(
    "/services",
    response_model=ManagedServiceOut,
    status_code=status.HTTP_201_CREATED,
)
def create_service(
    payload: ManagedServiceCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    _get(db, ServiceCategory, payload.category_id, "Category")
    if (
        db.query(ManagedService).filter(ManagedService.code == payload.code).first()
    ):
        raise HTTPException(status_code=409, detail="Service code already exists")
    values = payload.allowed_values
    service = ManagedService(**payload.model_dump(exclude={"allowed_values"}))
    db.add(service)
    db.flush()
    _sync_allowed_values(db, service, values)
    _audit(db, "managed_service", service.id, "created", user, after=payload.model_dump())
    db.commit()
    db.refresh(service)
    return service


@router.get("/services/{service_id}", response_model=ManagedServiceOut)
def get_service(
    service_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return _get(db, ManagedService, service_id, "Managed service")


@router.put("/services/{service_id}", response_model=ManagedServiceOut)
def update_service(
    service_id: int,
    payload: ManagedServiceUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    service = _get(db, ManagedService, service_id, "Managed service")
    before = _snapshot(service, list(payload.model_fields_set))
    if "category_id" in payload.model_fields_set and payload.category_id is not None:
        _get(db, ServiceCategory, payload.category_id, "Category")
    if "code" in payload.model_fields_set and payload.code:
        duplicate = (
            db.query(ManagedService)
            .filter(ManagedService.id != service_id, ManagedService.code == payload.code)
            .first()
        )
        if duplicate:
            raise HTTPException(status_code=409, detail="Service code already exists")
    _apply(
        service,
        payload,
        [
            "category_id",
            "code",
            "name",
            "description",
            "service_type",
            "configuration_type",
            "coverage",
            "frequency",
            "default_value_text",
            "default_value_number",
            "unit",
            "status",
            "sort_order",
        ],
    )
    if "allowed_values" in payload.model_fields_set and payload.allowed_values is not None:
        _sync_allowed_values(db, service, payload.allowed_values)
    _audit(
        db,
        "managed_service",
        service.id,
        "updated",
        user,
        before=before,
        after=_snapshot(service, list(payload.model_fields_set)),
    )
    db.commit()
    db.refresh(service)
    return service


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(
    service_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    service = _get(db, ManagedService, service_id, "Managed service")
    before = _snapshot(service, ["id", "code", "name"])
    _audit(db, "managed_service", service.id, "deleted", user, before=before)
    _delete_service(db, service)
    db.commit()


@router.patch("/services/{service_id}/status", response_model=ManagedServiceOut)
def set_service_status(
    service_id: int,
    payload: StatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    service = _get(db, ManagedService, service_id, "Managed service")
    service.status = payload.status
    _audit(
        db,
        "managed_service",
        service.id,
        "status_changed",
        user,
        summary=f"status -> {payload.status}",
    )
    db.commit()
    db.refresh(service)
    return service


@router.get("/services/{service_id}/values", response_model=Page[AllowedValueOut])
def list_allowed_values(
    service_id: int,
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    _get(db, ManagedService, service_id, "Managed service")
    query = (
        db.query(ServiceAllowedValue)
        .filter(ServiceAllowedValue.service_id == service_id)
        .order_by(ServiceAllowedValue.sort_order, ServiceAllowedValue.id)
    )
    return _page(query, limit, offset)


@router.post(
    "/services/{service_id}/values",
    response_model=AllowedValueOut,
    status_code=status.HTTP_201_CREATED,
)
def create_allowed_value(
    service_id: int,
    payload: AllowedValueCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    _get(db, ManagedService, service_id, "Managed service")
    if (
        db.query(ServiceAllowedValue)
        .filter(
            ServiceAllowedValue.service_id == service_id,
            ServiceAllowedValue.value == payload.value,
        )
        .first()
    ):
        raise HTTPException(status_code=409, detail="Allowed value already exists")
    value = ServiceAllowedValue(service_id=service_id, **payload.model_dump())
    db.add(value)
    db.commit()
    db.refresh(value)
    _audit(db, "allowed_value", value.id, "created", user, after=payload.model_dump())
    db.commit()
    return value


@router.put("/services/{service_id}/values/{value_id}", response_model=AllowedValueOut)
def update_allowed_value(
    service_id: int,
    value_id: int,
    payload: AllowedValueUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    value = _get(db, ServiceAllowedValue, value_id, "Allowed value")
    if value.service_id != service_id:
        raise HTTPException(status_code=404, detail="Allowed value not found")
    if "value" in payload.model_fields_set and payload.value:
        duplicate = (
            db.query(ServiceAllowedValue)
            .filter(
                ServiceAllowedValue.service_id == service_id,
                ServiceAllowedValue.id != value_id,
                ServiceAllowedValue.value == payload.value,
            )
            .first()
        )
        if duplicate:
            raise HTTPException(status_code=409, detail="Allowed value already exists")
    _apply(value, payload, ["value", "label", "sort_order"])
    _audit(db, "allowed_value", value.id, "updated", user, after=payload.model_dump())
    db.commit()
    db.refresh(value)
    return value


@router.delete(
    "/services/{service_id}/values/{value_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_allowed_value(
    service_id: int,
    value_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    value = _get(db, ServiceAllowedValue, value_id, "Allowed value")
    if value.service_id != service_id:
        raise HTTPException(status_code=404, detail="Allowed value not found")
    _audit(db, "allowed_value", value.id, "deleted", user)
    db.delete(value)
    db.commit()


@router.get("/plans", response_model=Page[ServicePlanOut])
def list_plans(
    search: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    current_only: bool = False,
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    query = db.query(ServicePlan).options(selectinload(ServicePlan.features))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(ServicePlan.name.ilike(term), ServicePlan.plan_key.ilike(term))
        )
    if status_filter:
        query = query.filter(ServicePlan.status == status_filter)
    if current_only:
        query = query.filter(ServicePlan.is_current.is_(True))
    query = query.order_by(ServicePlan.name, ServicePlan.version.desc(), ServicePlan.id)
    return _page(query, limit, offset)


@router.post(
    "/plans",
    response_model=ServicePlanOut,
    status_code=status.HTTP_201_CREATED,
)
def create_plan(
    payload: ServicePlanCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    if (
        db.query(ServicePlan)
        .filter(ServicePlan.plan_key == payload.plan_key, ServicePlan.version == 1)
        .first()
    ):
        raise HTTPException(status_code=409, detail="Plan key already exists")
    plan = ServicePlan(**payload.model_dump(), version=1, is_current=True)
    db.add(plan)
    db.commit()
    db.refresh(plan)
    _audit(db, "service_plan", plan.id, "created", user, after=payload.model_dump())
    db.commit()
    return plan


@router.get("/plans/{plan_id}", response_model=ServicePlanOut)
def get_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return _get(db, ServicePlan, plan_id, "Plan")


@router.put("/plans/{plan_id}", response_model=ServicePlanOut)
def update_plan(
    plan_id: int,
    payload: ServicePlanUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    plan = _get(db, ServicePlan, plan_id, "Plan")
    before = _snapshot(plan, list(payload.model_fields_set))
    if "plan_key" in payload.model_fields_set and payload.plan_key:
        duplicate = (
            db.query(ServicePlan)
            .filter(
                ServicePlan.id != plan_id,
                ServicePlan.plan_key == payload.plan_key,
                ServicePlan.version == plan.version,
            )
            .first()
        )
        if duplicate:
            raise HTTPException(status_code=409, detail="Plan key and version already exists")
    _apply(
        plan,
        payload,
        [
            "plan_key",
            "name",
            "description",
            "price_amount",
            "price_period",
            "currency",
            "status",
        ],
    )
    _audit(
        db,
        "service_plan",
        plan.id,
        "updated",
        user,
        before=before,
        after=_snapshot(plan, list(payload.model_fields_set)),
    )
    db.commit()
    db.refresh(plan)
    return plan


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    plan = _get(db, ServicePlan, plan_id, "Plan")
    before = _snapshot(plan, ["id", "plan_key", "version"])
    _audit(db, "service_plan", plan.id, "deleted", user, before=before)
    db.query(PlanServiceFeature).filter(PlanServiceFeature.plan_id == plan.id).delete(
        synchronize_session=False
    )
    db.delete(plan)
    db.commit()


@router.patch("/plans/{plan_id}/status", response_model=ServicePlanOut)
def set_plan_status(
    plan_id: int,
    payload: StatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    plan = _get(db, ServicePlan, plan_id, "Plan")
    plan.status = payload.status
    _audit(
        db,
        "service_plan",
        plan.id,
        "status_changed",
        user,
        summary=f"status -> {payload.status}",
    )
    db.commit()
    db.refresh(plan)
    return plan


@router.get("/plans/{plan_id}/versions", response_model=Page[ServicePlanOut])
def list_plan_versions(
    plan_id: int,
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    plan = _get(db, ServicePlan, plan_id, "Plan")
    query = (
        db.query(ServicePlan)
        .options(selectinload(ServicePlan.features))
        .filter(ServicePlan.plan_key == plan.plan_key)
        .order_by(ServicePlan.version.desc())
    )
    return _page(query, limit, offset)


@router.post(
    "/plans/{plan_id}/versions",
    response_model=ServicePlanOut,
    status_code=status.HTTP_201_CREATED,
)
def create_plan_version(
    plan_id: int,
    payload: PlanVersionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    plan = _get(db, ServicePlan, plan_id, "Plan")
    next_version = (
        db.query(func.max(ServicePlan.version))
        .filter(ServicePlan.plan_key == plan.plan_key)
        .scalar()
        or 0
    ) + 1
    new_plan = ServicePlan(
        plan_key=plan.plan_key,
        name=plan.name,
        description=payload.description if payload.description is not None else plan.description,
        version=next_version,
        is_current=True,
        price_amount=(
            payload.price_amount if payload.price_amount is not None else plan.price_amount
        ),
        price_period=payload.price_period or plan.price_period,
        currency=payload.currency or plan.currency,
        status=plan.status,
    )
    db.query(ServicePlan).filter(ServicePlan.plan_key == plan.plan_key).update(
        {ServicePlan.is_current: False}, synchronize_session=False
    )
    db.add(new_plan)
    db.flush()
    if payload.copy_features:
        for feature in plan.features:
            db.add(
                PlanServiceFeature(
                    plan_id=new_plan.id,
                    service_id=feature.service_id,
                    value_text=feature.value_text,
                    value_number=feature.value_number,
                    value_boolean=feature.value_boolean,
                    allowed_value_id=feature.allowed_value_id,
                    coverage=feature.coverage,
                    frequency=feature.frequency,
                    response_minutes=feature.response_minutes,
                    resolution_minutes=feature.resolution_minutes,
                    sla_percent=feature.sla_percent,
                    notes=feature.notes,
                )
            )
    _audit(
        db,
        "service_plan",
        new_plan.id,
        "version_created",
        user,
        summary=f"version {next_version} from {plan.version}",
    )
    db.commit()
    db.refresh(new_plan)
    return new_plan


@router.get("/plans/{plan_id}/features", response_model=Page[PlanFeatureOut])
def list_plan_features(
    plan_id: int,
    limit: int = Query(default=500, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    _get(db, ServicePlan, plan_id, "Plan")
    query = (
        db.query(PlanServiceFeature)
        .options(
            selectinload(PlanServiceFeature.service).selectinload(ManagedService.category),
            selectinload(PlanServiceFeature.allowed_value),
        )
        .filter(PlanServiceFeature.plan_id == plan_id)
        .order_by(PlanServiceFeature.id)
    )
    return _page(query, limit, offset)


@router.put(
    "/plans/{plan_id}/features/{service_id}",
    response_model=PlanFeatureOut,
)
def save_plan_feature(
    plan_id: int,
    service_id: int,
    payload: PlanFeatureValueInput,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    plan = _get(db, ServicePlan, plan_id, "Plan")
    service = _get(db, ManagedService, service_id, "Managed service")
    feature_payload = PlanFeatureInput(**payload.model_dump(), service_id=service_id)
    feature = _upsert_feature(db, plan, feature_payload)
    _audit(
        db,
        "plan_feature",
        feature.id,
        "saved",
        user,
        after=_feature_values(db, service, feature_payload),
    )
    db.commit()
    db.refresh(feature)
    return feature


@router.post("/plans/{plan_id}/features/bulk", response_model=Page[PlanFeatureOut])
def bulk_save_plan_features(
    plan_id: int,
    payload: PlanFeatureBulk,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    plan = _get(db, ServicePlan, plan_id, "Plan")
    features = [_upsert_feature(db, plan, item) for item in payload.features]
    _audit(
        db,
        "service_plan",
        plan.id,
        "features_bulk_saved",
        user,
        summary=f"{len(features)} features saved",
    )
    db.commit()
    for feature in features:
        db.refresh(feature)
    return {"items": features, "total": len(features), "limit": len(features), "offset": 0}


@router.get("/comparison", response_model=ComparisonOut)
def comparison(
    category_id: int | None = None,
    search: str | None = None,
    expand: bool = False,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    plans_query = db.query(ServicePlan).filter(ServicePlan.status == "active")
    if not expand:
        plans_query = plans_query.filter(ServicePlan.is_current.is_(True))
    plans = plans_query.order_by(ServicePlan.name, ServicePlan.version.desc()).all()
    plan_map = {plan.id: plan for plan in plans}

    services_query = db.query(ManagedService).options(
        selectinload(ManagedService.category),
        selectinload(ManagedService.allowed_values),
    )
    if not expand:
        services_query = services_query.filter(ManagedService.status == "active")
    if category_id is not None:
        services_query = services_query.filter(ManagedService.category_id == category_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        services_query = services_query.filter(
            or_(ManagedService.name.ilike(term), ManagedService.code.ilike(term))
        )
    services = services_query.order_by(
        ManagedService.sort_order, ManagedService.id
    ).all()

    feature_query = db.query(PlanServiceFeature)
    if plans:
        feature_query = feature_query.filter(
            PlanServiceFeature.plan_id.in_(plan_map.keys())
        )
    features = {}
    for feature in feature_query.all():
        features[(feature.plan_id, feature.service_id)] = feature

    grouped: dict[int, ComparisonGroup] = {}
    for service in services:
        category = service.category
        group = grouped.get(category.id)
        if not group:
            group = ComparisonGroup(
                category_id=category.id,
                category_name=category.name,
                display_order=category.display_order,
                rows=[],
            )
            grouped[category.id] = group
        values = []
        for plan in plans:
            feature = features.get((plan.id, service.id))
            values.append(
                ComparisonValue(
                    plan_key=plan.plan_key,
                    plan_name=plan.name,
                    value=feature.display_value if feature else None,
                    feature_id=feature.id if feature else None,
                )
            )
        group.rows.append(
            ComparisonRow(
                service_id=service.id,
                service_code=service.code,
                service_name=service.name,
                configuration_type=service.configuration_type,
                values=values,
            )
        )

    return ComparisonOut(
        plans=[ServicePlanOut.model_validate(plan) for plan in plans],
        groups=sorted(grouped.values(), key=lambda group: (group.display_order, group.category_id)),
    )


@router.get("/audit", response_model=Page[ServiceAuditLogOut])
def list_audit(
    entity_type: str | None = None,
    entity_id: int | None = None,
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    query = db.query(ServiceAuditLog)
    if entity_type:
        query = query.filter(ServiceAuditLog.entity_type == entity_type)
    if entity_id is not None:
        query = query.filter(ServiceAuditLog.entity_id == entity_id)
    query = query.order_by(ServiceAuditLog.created_at.desc(), ServiceAuditLog.id.desc())
    return _page(query, limit, offset)


@router.get("/sla-profiles", response_model=Page[SlaProfileOut])
def list_sla_profiles(
    search: str | None = None,
    scope: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    query = db.query(SlaProfile).options(
        selectinload(SlaProfile.rules),
        selectinload(SlaProfile.change_rules),
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(SlaProfile.name.ilike(term), SlaProfile.code.ilike(term))
        )
    if scope:
        query = query.filter(SlaProfile.scope == scope)
    if status_filter:
        query = query.filter(SlaProfile.status == status_filter)
    query = query.order_by(SlaProfile.scope, SlaProfile.name)
    return _page(query, limit, offset)


@router.post(
    "/sla-profiles",
    response_model=SlaProfileOut,
    status_code=status.HTTP_201_CREATED,
)
def create_sla_profile(
    payload: SlaProfileCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    if db.query(SlaProfile).filter(SlaProfile.code == payload.code).first():
        raise HTTPException(status_code=409, detail="SLA profile code already exists")
    profile = SlaProfile(**payload.model_dump())
    db.add(profile)
    db.commit()
    db.refresh(profile)
    _audit(db, "sla_profile", profile.id, "created", user, after=payload.model_dump())
    db.commit()
    return profile


@router.get("/sla-profiles/{profile_id}", response_model=SlaProfileOut)
def get_sla_profile(
    profile_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return _get(db, SlaProfile, profile_id, "SLA profile")


@router.put("/sla-profiles/{profile_id}", response_model=SlaProfileOut)
def update_sla_profile(
    profile_id: int,
    payload: SlaProfileUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    profile = _get(db, SlaProfile, profile_id, "SLA profile")
    before = _snapshot(profile, list(payload.model_fields_set))
    if "code" in payload.model_fields_set and payload.code:
        if (
            db.query(SlaProfile)
            .filter(SlaProfile.id != profile_id, SlaProfile.code == payload.code)
            .first()
        ):
            raise HTTPException(status_code=409, detail="SLA profile code already exists")
    _apply(profile, payload, ["code", "name", "scope", "description", "status"])
    _audit(
        db,
        "sla_profile",
        profile.id,
        "updated",
        user,
        before=before,
        after=_snapshot(profile, list(payload.model_fields_set)),
    )
    db.commit()
    db.refresh(profile)
    return profile


@router.delete("/sla-profiles/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sla_profile(
    profile_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    profile = _get(db, SlaProfile, profile_id, "SLA profile")
    _audit(
        db,
        "sla_profile",
        profile.id,
        "deleted",
        user,
        before=_snapshot(profile, ["id", "code", "name"]),
    )
    db.query(SlaRule).filter(SlaRule.profile_id == profile_id).delete(synchronize_session=False)
    db.query(ChangeSlaRule).filter(ChangeSlaRule.profile_id == profile_id).delete(
        synchronize_session=False
    )
    db.delete(profile)
    db.commit()


@router.patch("/sla-profiles/{profile_id}/status", response_model=SlaProfileOut)
def set_sla_profile_status(
    profile_id: int,
    payload: StatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    profile = _get(db, SlaProfile, profile_id, "SLA profile")
    profile.status = payload.status
    _audit(
        db,
        "sla_profile",
        profile.id,
        "status_changed",
        user,
        summary=f"status -> {payload.status}",
    )
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/sla-profiles/{profile_id}/rules", response_model=Page[SlaRuleOut])
def list_sla_rules(
    profile_id: int,
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    _get(db, SlaProfile, profile_id, "SLA profile")
    query = (
        db.query(SlaRule)
        .options(selectinload(SlaRule.plan))
        .filter(SlaRule.profile_id == profile_id)
        .order_by(SlaRule.sort_order, SlaRule.priority_code, SlaRule.id)
    )
    return _page(query, limit, offset)


@router.post(
    "/sla-profiles/{profile_id}/rules",
    response_model=SlaRuleOut,
    status_code=status.HTTP_201_CREATED,
)
def create_sla_rule(
    profile_id: int,
    payload: SlaRuleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    _get(db, SlaProfile, profile_id, "SLA profile")
    if payload.plan_id is not None:
        _get(db, ServicePlan, payload.plan_id, "Plan")
    if (
        db.query(SlaRule)
        .filter(
            SlaRule.profile_id == profile_id,
            SlaRule.plan_id == payload.plan_id,
            SlaRule.priority_code == payload.priority_code,
        )
        .first()
    ):
        raise HTTPException(status_code=409, detail="SLA rule already exists")
    rule = SlaRule(profile_id=profile_id, **payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    _audit(db, "sla_rule", rule.id, "created", user, after=payload.model_dump())
    db.commit()
    return rule


@router.put("/sla-profiles/{profile_id}/rules/{rule_id}", response_model=SlaRuleOut)
def update_sla_rule(
    profile_id: int,
    rule_id: int,
    payload: SlaRuleUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    rule = _get(db, SlaRule, rule_id, "SLA rule")
    if rule.profile_id != profile_id:
        raise HTTPException(status_code=404, detail="SLA rule not found")
    if "plan_id" in payload.model_fields_set and payload.plan_id is not None:
        _get(db, ServicePlan, payload.plan_id, "Plan")
    priority_code = payload.priority_code or rule.priority_code
    plan_id = payload.plan_id if "plan_id" in payload.model_fields_set else rule.plan_id
    if (
        db.query(SlaRule)
        .filter(
            SlaRule.id != rule_id,
            SlaRule.profile_id == profile_id,
            SlaRule.plan_id == plan_id,
            SlaRule.priority_code == priority_code,
        )
        .first()
    ):
        raise HTTPException(status_code=409, detail="SLA rule already exists")
    _apply(
        rule,
        payload,
        [
            "plan_id",
            "priority_code",
            "priority_label",
            "response_value",
            "response_unit",
            "resolution_value",
            "resolution_unit",
            "sort_order",
        ],
    )
    _audit(db, "sla_rule", rule.id, "updated", user, after=payload.model_dump())
    db.commit()
    db.refresh(rule)
    return rule


@router.delete(
    "/sla-profiles/{profile_id}/rules/{rule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_sla_rule(
    profile_id: int,
    rule_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    rule = _get(db, SlaRule, rule_id, "SLA rule")
    if rule.profile_id != profile_id:
        raise HTTPException(status_code=404, detail="SLA rule not found")
    _audit(db, "sla_rule", rule.id, "deleted", user)
    db.delete(rule)
    db.commit()


@router.get(
    "/sla-profiles/{profile_id}/change-rules",
    response_model=Page[ChangeSlaRuleOut],
)
def list_change_sla_rules(
    profile_id: int,
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    _get(db, SlaProfile, profile_id, "SLA profile")
    query = (
        db.query(ChangeSlaRule)
        .filter(ChangeSlaRule.profile_id == profile_id)
        .order_by(ChangeSlaRule.sort_order, ChangeSlaRule.id)
    )
    return _page(query, limit, offset)


@router.post(
    "/sla-profiles/{profile_id}/change-rules",
    response_model=ChangeSlaRuleOut,
    status_code=status.HTTP_201_CREATED,
)
def create_change_sla_rule(
    profile_id: int,
    payload: ChangeSlaRuleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    _get(db, SlaProfile, profile_id, "SLA profile")
    if (
        db.query(ChangeSlaRule)
        .filter(
            ChangeSlaRule.profile_id == profile_id,
            ChangeSlaRule.change_type == payload.change_type,
        )
        .first()
    ):
        raise HTTPException(status_code=409, detail="Change SLA rule already exists")
    rule = ChangeSlaRule(profile_id=profile_id, **payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    _audit(db, "change_sla_rule", rule.id, "created", user, after=payload.model_dump())
    db.commit()
    return rule


@router.put(
    "/sla-profiles/{profile_id}/change-rules/{rule_id}",
    response_model=ChangeSlaRuleOut,
)
def update_change_sla_rule(
    profile_id: int,
    rule_id: int,
    payload: ChangeSlaRuleUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    rule = _get(db, ChangeSlaRule, rule_id, "Change SLA rule")
    if rule.profile_id != profile_id:
        raise HTTPException(status_code=404, detail="Change SLA rule not found")
    if "change_type" in payload.model_fields_set and payload.change_type:
        if (
            db.query(ChangeSlaRule)
            .filter(
                ChangeSlaRule.id != rule_id,
                ChangeSlaRule.profile_id == profile_id,
                ChangeSlaRule.change_type == payload.change_type,
            )
            .first()
        ):
            raise HTTPException(status_code=409, detail="Change SLA rule already exists")
    _apply(
        rule,
        payload,
        [
            "change_type",
            "approval_body",
            "resolution_value",
            "resolution_unit",
            "sort_order",
        ],
    )
    _audit(db, "change_sla_rule", rule.id, "updated", user, after=payload.model_dump())
    db.commit()
    db.refresh(rule)
    return rule


@router.delete(
    "/sla-profiles/{profile_id}/change-rules/{rule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_change_sla_rule(
    profile_id: int,
    rule_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    rule = _get(db, ChangeSlaRule, rule_id, "Change SLA rule")
    if rule.profile_id != profile_id:
        raise HTTPException(status_code=404, detail="Change SLA rule not found")
    _audit(db, "change_sla_rule", rule.id, "deleted", user)
    db.delete(rule)
    db.commit()
