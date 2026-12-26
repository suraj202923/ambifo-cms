import json
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models.crm import Customer
from ..models.manage_services import (
    ChangeSlaRule,
    ManagedService,
    ServiceAuditLog,
    ServiceChangeRecord,
    ServiceIncident,
    SlaProfile,
    SlaRule,
)
from ..models.user import User
from ..schemas.manage_services import (
    Page,
    ServiceChangeCreate,
    ServiceChangeOut,
    ServiceChangeUpdate,
    ServiceIncidentCreate,
    ServiceIncidentOut,
    ServiceIncidentUpdate,
)

router = APIRouter(prefix="/api/service-operations", tags=["service-operations"])

_UNIT_MINUTES = {
    "minute": 1,
    "minutes": 1,
    "min": 1,
    "mins": 1,
    "hour": 60,
    "hours": 60,
    "hr": 60,
    "hrs": 60,
    "day": 1440,
    "days": 1440,
}


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _page(query, limit: int, offset: int) -> dict[str, Any]:
    return {
        "items": query.limit(limit).offset(offset).all(),
        "total": query.count(),
        "limit": limit,
        "offset": offset,
    }


def _get(db: Session, model, row_id: int, label: str):
    row = db.get(model, row_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
    return row


def _validate_refs(db: Session, customer_id: int | None, service_id: int | None) -> None:
    if customer_id is not None and not db.get(Customer, customer_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Customer not found")
    if service_id is not None and not db.get(ManagedService, service_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Managed service not found")


def _audit(
    db: Session,
    user: User,
    entity_type: str,
    entity_id: int,
    action: str,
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


def _to_dict(row) -> dict[str, Any]:
    return {
        column.name: getattr(row, column.name)
        for column in row.__table__.columns
    }


def _apply(row, payload, fields: list[str]) -> None:
    data = payload.model_dump(exclude_unset=True)
    for field in fields:
        if field in data:
            value = data[field]
            if isinstance(value, datetime):
                value = _naive(value)
            setattr(row, field, value)


def _minutes(value: str | None, unit: str | None) -> int | None:
    if value is None:
        return None
    multiplier = _UNIT_MINUTES.get((unit or "").lower())
    if multiplier is None:
        return None
    try:
        return max(0, int(float(value) * multiplier))
    except (TypeError, ValueError):
        return None


def _incident_rules(db: Session) -> list[tuple[SlaProfile, SlaRule]]:
    profiles = (
        db.query(SlaProfile)
        .options(selectinload(SlaProfile.rules))
        .filter(SlaProfile.status == "active", SlaProfile.scope.in_(["general_incident", "package_incident"]))
        .order_by(SlaProfile.id)
        .all()
    )
    rules: list[tuple[SlaProfile, SlaRule]] = []
    for profile in profiles:
        for rule in sorted(profile.rules, key=lambda r: (r.sort_order, r.id)):
            rules.append((profile, rule))
    rules.sort(key=lambda pair: (0 if pair[0].scope == "general_incident" else 1, pair[1].sort_order, pair[1].id))
    return rules


def _find_incident_rule(db: Session, priority_code: str) -> tuple[SlaProfile, SlaRule] | None:
    for pair in _incident_rules(db):
        if pair[1].priority_code == priority_code:
            return pair
    return None


def _find_change_rule(db: Session, change_type: str) -> tuple[SlaProfile, ChangeSlaRule] | None:
    profiles = (
        db.query(SlaProfile)
        .options(selectinload(SlaProfile.change_rules))
        .filter(SlaProfile.status == "active", SlaProfile.scope == "change_request")
        .order_by(SlaProfile.id)
        .all()
    )
    for profile in profiles:
        for rule in sorted(profile.change_rules, key=lambda r: (r.sort_order, r.id)):
            if rule.change_type.lower() == change_type.lower():
                return profile, rule
    return None


def _next_number(db: Session, model, column, prefix: str) -> str:
    pattern = f"{prefix}%"
    matching = db.query(column).filter(column.like(pattern)).all()
    numbers = {value for (value,) in matching}
    counter = len(numbers) + 1
    while True:
        candidate = f"{prefix}{counter:04d}"
        if candidate not in numbers:
            return candidate
        counter += 1


def _incident_out(row: ServiceIncident, db: Session) -> ServiceIncidentOut:
    data = ServiceIncidentOut.model_validate(row)
    pair = _find_incident_rule(db, row.priority_code)
    if pair:
        profile, rule = pair
        data.sla_profile_code = profile.code
        data.response_target_label = rule.display_response
        data.resolution_target_label = rule.display_resolution
        if row.response_at is not None and row.response_due_at is not None:
            data.response_sla_met = row.response_at <= row.response_due_at
        if row.resolved_at is not None and row.resolution_due_at is not None:
            data.resolution_sla_met = row.resolved_at <= row.resolution_due_at
    return data


def _change_out(row: ServiceChangeRecord, db: Session) -> ServiceChangeOut:
    data = ServiceChangeOut.model_validate(row)
    pair = _find_change_rule(db, row.change_type)
    if pair:
        _, rule = pair
        data.approval_body = rule.approval_body
        data.resolution_target_label = rule.display_resolution
    return data


def _sync_incident_sla(row: ServiceIncident, db: Session) -> None:
    pair = _find_incident_rule(db, row.priority_code)
    if not pair:
        row.sla_profile_code = None
        row.response_due_at = None
        row.resolution_due_at = None
        return
    profile, rule = pair
    row.sla_profile_code = profile.code
    row.priority_label = rule.priority_label or row.priority_label
    baseline = _naive(row.reported_at) or _now()
    response_minutes = _minutes(rule.response_value, rule.response_unit)
    resolution_minutes = _minutes(rule.resolution_value, rule.resolution_unit)

    row.response_due_at = baseline + timedelta(minutes=response_minutes) if response_minutes is not None else None
    row.resolution_due_at = baseline + timedelta(minutes=resolution_minutes) if resolution_minutes is not None else None
    if row.response_at is not None and row.response_due_at is not None:
        row.response_sla_met = row.response_at <= row.response_due_at
    if row.resolved_at is not None and row.resolution_due_at is not None:
        row.resolution_sla_met = row.resolved_at <= row.resolution_due_at


def _sync_change_sla(row: ServiceChangeRecord, db: Session) -> None:
    pair = _find_change_rule(db, row.change_type)
    if not pair:
        row.approval_body = None
        row.due_at = None
        return
    _, rule = pair
    row.approval_body = rule.approval_body
    baseline = _naive(row.requested_at) or _now()
    resolution_minutes = _minutes(rule.resolution_value, rule.resolution_unit)

    row.due_at = baseline + timedelta(minutes=resolution_minutes) if resolution_minutes is not None else None


INCIDENT_FIELDS = [
    "customer_id", "service_id", "title", "description", "category", "priority_code",
    "priority_label", "status", "reported_by", "assigned_to", "reported_at", "response_at",
    "resolved_at", "closed_at", "root_cause", "resolution_notes", "notes",
]
CHANGE_FIELDS = [
    "customer_id", "service_id", "title", "description", "change_type", "status",
    "risk_level", "requested_by", "assigned_to", "approval_status", "approved_by",
    "approved_at", "requested_at", "scheduled_at", "completed_at", "implementation_plan",
    "rollback_plan", "notes",
]


@router.get("/incidents", response_model=Page[ServiceIncidentOut])
def list_incidents(
    customer_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    priority_code: str | None = None,
    search: str | None = None,
    limit: int = Query(default=100, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    query = db.query(ServiceIncident).options(
        selectinload(ServiceIncident.customer),
        selectinload(ServiceIncident.service),
    )
    if customer_id is not None:
        query = query.filter(ServiceIncident.customer_id == customer_id)
    if status_filter:
        query = query.filter(ServiceIncident.status == status_filter)
    if priority_code:
        query = query.filter(ServiceIncident.priority_code == priority_code)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                ServiceIncident.incident_number.ilike(term),
                ServiceIncident.title.ilike(term),
                ServiceIncident.description.ilike(term),
            )
        )
    query = query.order_by(ServiceIncident.created_at.desc(), ServiceIncident.id.desc())
    page = _page(query, limit, offset)
    page["items"] = [_incident_out(row, db) for row in page["items"]]
    return page


@router.get("/incidents/{incident_id}", response_model=ServiceIncidentOut)
def get_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    row = _get(db, ServiceIncident, incident_id, "Incident")
    return _incident_out(row, db)


@router.post("/incidents", response_model=ServiceIncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: ServiceIncidentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    _validate_refs(db, payload.customer_id, payload.service_id)
    data = payload.model_dump()
    for key in ("reported_at", "response_at", "resolved_at", "closed_at"):
        data[key] = _naive(data[key])
    row = ServiceIncident(
        incident_number=_next_number(db, ServiceIncident, ServiceIncident.incident_number, f"INC-{_now():%Y%m}-"),
        **data,
    )
    if not row.reported_at:
        row.reported_at = _now()
    _sync_incident_sla(row, db)
    db.add(row)
    db.flush()
    _audit(db, user, "incident", row.id, "create", after=_to_dict(row), summary=f"Created {row.incident_number}")
    db.commit()
    db.refresh(row)
    return _incident_out(row, db)


@router.patch("/incidents/{incident_id}", response_model=ServiceIncidentOut)
def update_incident(
    incident_id: int,
    payload: ServiceIncidentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    row = _get(db, ServiceIncident, incident_id, "Incident")
    update_data = payload.model_dump(exclude_unset=True)
    _validate_refs(db, update_data.get("customer_id", row.customer_id), update_data.get("service_id", row.service_id))
    before = _to_dict(row)
    _apply(row, payload, INCIDENT_FIELDS)
    if "priority_code" in update_data or "reported_at" in update_data:
        _sync_incident_sla(row, db)
    if row.response_at is not None and row.response_due_at is not None:
        row.response_sla_met = row.response_at <= row.response_due_at
    if row.resolved_at is not None and row.resolution_due_at is not None:
        row.resolution_sla_met = row.resolved_at <= row.resolution_due_at
    if row.status == "closed" and row.closed_at is None:
        row.closed_at = _now()
    _audit(db, user, "incident", row.id, "update", before=before, after=_to_dict(row), summary=f"Updated {row.incident_number}")
    db.commit()
    db.refresh(row)
    return _incident_out(row, db)


@router.delete("/incidents/{incident_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    row = _get(db, ServiceIncident, incident_id, "Incident")
    before = _to_dict(row)
    number = row.incident_number
    db.delete(row)
    _audit(db, user, "incident", incident_id, "delete", before=before, summary=f"Deleted {number}")
    db.commit()


@router.get("/changes", response_model=Page[ServiceChangeOut])
def list_changes(
    customer_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    change_type: str | None = None,
    search: str | None = None,
    limit: int = Query(default=100, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    query = db.query(ServiceChangeRecord).options(
        selectinload(ServiceChangeRecord.customer),
        selectinload(ServiceChangeRecord.service),
    )
    if customer_id is not None:
        query = query.filter(ServiceChangeRecord.customer_id == customer_id)
    if status_filter:
        query = query.filter(ServiceChangeRecord.status == status_filter)
    if change_type:
        query = query.filter(ServiceChangeRecord.change_type == change_type)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                ServiceChangeRecord.change_number.ilike(term),
                ServiceChangeRecord.title.ilike(term),
                ServiceChangeRecord.description.ilike(term),
            )
        )
    query = query.order_by(ServiceChangeRecord.created_at.desc(), ServiceChangeRecord.id.desc())
    page = _page(query, limit, offset)
    page["items"] = [_change_out(row, db) for row in page["items"]]
    return page


@router.get("/changes/{change_id}", response_model=ServiceChangeOut)
def get_change(
    change_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    row = _get(db, ServiceChangeRecord, change_id, "Change")
    return _change_out(row, db)


@router.post("/changes", response_model=ServiceChangeOut, status_code=status.HTTP_201_CREATED)
def create_change(
    payload: ServiceChangeCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    _validate_refs(db, payload.customer_id, payload.service_id)
    data = payload.model_dump()
    for key in ("approved_at", "requested_at", "scheduled_at", "completed_at"):
        data[key] = _naive(data[key])
    row = ServiceChangeRecord(
        change_number=_next_number(db, ServiceChangeRecord, ServiceChangeRecord.change_number, f"CHG-{_now():%Y%m}-"),
        **data,
    )
    if not row.requested_at:
        row.requested_at = _now()
    _sync_change_sla(row, db)
    db.add(row)
    db.flush()
    _audit(db, user, "change", row.id, "create", after=_to_dict(row), summary=f"Created {row.change_number}")
    db.commit()
    db.refresh(row)
    return _change_out(row, db)


@router.patch("/changes/{change_id}", response_model=ServiceChangeOut)
def update_change(
    change_id: int,
    payload: ServiceChangeUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    row = _get(db, ServiceChangeRecord, change_id, "Change")
    update_data = payload.model_dump(exclude_unset=True)
    _validate_refs(db, update_data.get("customer_id", row.customer_id), update_data.get("service_id", row.service_id))
    before = _to_dict(row)
    _apply(row, payload, CHANGE_FIELDS)
    if "change_type" in update_data or "requested_at" in update_data:
        _sync_change_sla(row, db)
    _audit(db, user, "change", row.id, "update", before=before, after=_to_dict(row), summary=f"Updated {row.change_number}")
    db.commit()
    db.refresh(row)
    return _change_out(row, db)


@router.delete("/changes/{change_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_change(
    change_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    row = _get(db, ServiceChangeRecord, change_id, "Change")
    before = _to_dict(row)
    number = row.change_number
    db.delete(row)
    _audit(db, user, "change", change_id, "delete", before=before, summary=f"Deleted {number}")
    db.commit()
