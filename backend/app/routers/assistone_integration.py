import logging
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..deps import get_current_user
from ..models.crm import Customer, OpportunityHistory
from ..models.user import User
from ..services.assistone_auth import crm_service_token, verify_assistone_service_token
from .assistone_tasks import (
    apply_assistone_sync,
    assert_customer_access,
    parse_due_at,
    resolve_owner,
    task_out,
)

router = APIRouter(prefix="/api", tags=["assistone-integration"])

logger = logging.getLogger(__name__)


def _crm_claims(user: User, customer: Customer) -> dict[str, Any]:
    return {
        "crm_user_id": user.id,
        "email": user.email,
        "is_admin": user.is_admin,
        "assignee_customer_ids": [customer.id] if customer.assign_to_user_id == user.id else [],
    }


def _assistone_request(
    method: str,
    path: str,
    user: User,
    customer: Customer,
    settings: Settings,
    *,
    json_body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    token = crm_service_token(_crm_claims(user, customer), settings)
    if not token:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="AssistOne integration not configured")
    url = f"{settings.assistone_api_url.rstrip('/')}{path}"
    try:
        response = httpx.request(method, url, headers={"Authorization": f"Bearer {token}"}, json=json_body, timeout=10.0)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="AssistOne unreachable") from exc
    if response.status_code >= 400:
        detail = "AssistOne request failed"
        try:
            body = response.json()
            detail = body.get("error", {}).get("message") or body.get("detail") or detail
        except Exception:
            pass
        mapped = status.HTTP_403_FORBIDDEN if response.status_code == 403 else status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=mapped, detail=detail)
    return response.json()


def _record_assistone_access(db: Session, *, customer_id: int, actor: User, action: str, summary: str) -> None:
    db.add(
        OpportunityHistory(
            customer_id=customer_id,
            changed_by=f"AssistOne:{actor.username}",
            action=action,
            tag_name="assistone",
            changes_summary=summary[:6000],
            created_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
    )
    db.commit()


class AssistOneActionItemIn(BaseModel):
    idempotency_key: str = Field(min_length=3, max_length=128)
    title: str = Field(min_length=1, max_length=512)
    description: str | None = None
    owner_email: str | None = None
    due_at: str | None = None


class AssistOneSyncIn(BaseModel):
    source_meeting_id: str | None = None
    summary_version_id: str | None = None
    crm_customer_id: int
    approved_by: int | None = None
    summary_text: str | None = None
    action_items: list[AssistOneActionItemIn] = Field(default_factory=list)


class ManualTaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=512)
    description: str | None = None
    owner_email: str | None = None
    due_at: str | None = None


@router.post("/integrations/assistone/sync")
def assistone_sync(
    payload: AssistOneSyncIn,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    principal = verify_assistone_service_token(authorization, settings)
    if payload.approved_by != principal.crm_user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Approver does not match service token")
    actor = db.get(User, payload.approved_by)
    if not actor or not actor.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Approver not found or inactive")
    customer = db.get(Customer, payload.crm_customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    assert_customer_access(db, actor, customer, principal.assignee_customer_ids)
    return apply_assistone_sync(
        db,
        customer=customer,
        actor=actor,
        source_meeting_id=payload.source_meeting_id,
        summary_version_id=payload.summary_version_id,
        summary_text=payload.summary_text,
        action_items=[item.model_dump() for item in payload.action_items],
    )


@router.get("/customers/{customer_id}/tasks")
def list_customer_tasks(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    assert_customer_access(db, current_user, customer)
    from ..models.assistone_integration import CrmTask

    rows = (
        db.query(CrmTask)
        .filter(CrmTask.customer_id == customer_id)
        .order_by(CrmTask.created_at.desc(), CrmTask.id.desc())
        .all()
    )
    return [task_out(row) for row in rows]


@router.post("/customers/{customer_id}/tasks", status_code=status.HTTP_201_CREATED)
def create_manual_task(
    customer_id: int,
    payload: ManualTaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    assert_customer_access(db, current_user, customer)
    from ..models.assistone_integration import CrmTask

    task = CrmTask(
        customer_id=customer_id,
        title=payload.title.strip(),
        description=payload.description,
        due_at=parse_due_at(payload.due_at),
        source="manual",
        idempotency_key=f"manual:{uuid4()}",
        created_by=current_user.id,
        owner_user_id=resolve_owner(db, payload.owner_email),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task_out(task)


@router.post("/customers/{customer_id}/assistone/tasks")
def create_assistone_task_from_crm(
    customer_id: int,
    payload: AssistOneSyncIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    assert_customer_access(db, current_user, customer)
    approved_by = payload.approved_by if payload.approved_by is not None else current_user.id
    if payload.crm_customer_id != customer_id or approved_by != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid customer or approver")
    return apply_assistone_sync(
        db,
        customer=customer,
        actor=current_user,
        source_meeting_id=payload.source_meeting_id,
        summary_version_id=payload.summary_version_id,
        summary_text=payload.summary_text,
        action_items=[item.model_dump() for item in payload.action_items],
    )


@router.get("/assistone/status")
def assistone_status(
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    configured = bool(settings.assistone_api_url and settings.assistone_api_signing_key and len(settings.assistone_api_signing_key) >= 32)
    return {
        "configured": configured,
        "api_url_set": bool(settings.assistone_api_url),
        "signing_key_set": bool(settings.assistone_api_signing_key),
        "user_email": current_user.email,
    }


@router.get("/assistone/meetings")
def assistone_meetings(
    status: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    token = crm_service_token(
        {
            "crm_user_id": current_user.id,
            "email": current_user.email,
            "is_admin": current_user.is_admin,
            "assignee_customer_ids": [c[0] for c in db.query(Customer.id).filter(Customer.assign_to_user_id == current_user.id).all()] if not current_user.is_admin else [],
        },
        settings,
    )
    if not token or not settings.assistone_api_url:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="AssistOne integration not configured")
    url = f"{settings.assistone_api_url.rstrip('/')}/api/v1/meetings"
    params = {"status": status} if status else None
    try:
        response = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, params=params, timeout=10.0)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="AssistOne unreachable") from exc
    if response.status_code >= 400:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="AssistOne request failed")
    data = response.json()
    return data if isinstance(data, list) else []


@router.post("/assistone/connect")
def assistone_connect(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    token = crm_service_token(
        {
            "crm_user_id": current_user.id,
            "email": current_user.email,
            "is_admin": current_user.is_admin,
            "assignee_customer_ids": [c[0] for c in db.query(Customer.id).filter(Customer.assign_to_user_id == current_user.id).all()] if not current_user.is_admin else [],
        },
        settings,
    )
    if not token or not settings.assistone_api_url:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="AssistOne integration not configured")
    url = f"{settings.assistone_api_url.rstrip('/')}/api/v1/integrations/crm/connect"
    try:
        response = httpx.post(url, headers={"Authorization": f"Bearer {token}"}, json={"crm_user_id": current_user.id, "email": current_user.email, "consent_status": "delegated"}, timeout=10.0)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="AssistOne unreachable") from exc
    if response.status_code >= 400:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="AssistOne request failed")
    return response.json()


@router.get("/customers/{customer_id}/assistone/meetings")
def customer_assistone_meetings(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    assert_customer_access(db, current_user, customer)
    data = _assistone_request(
        "GET",
        f"/api/v1/integrations/crm/customers/{customer_id}/meetings",
        current_user,
        customer,
        settings,
    )
    if isinstance(data, dict):
        data["customer"] = {
            "id": customer.id,
            "customer_name": customer.customer_name,
            "account_name": customer.account_name,
            "email": customer.email,
            "opportunity_id": customer.opportunity_id,
        }
    meeting_count = len(data.get("meetings", [])) if isinstance(data, dict) else 0
    _record_assistone_access(
        db,
        customer_id=customer.id,
        actor=current_user,
        action="assistone_meetings_viewed",
        summary=f"Viewed AssistOne meeting history ({meeting_count} meeting(s)) for {customer.customer_name}.",
    )
    return data


class CrmLinkRequest(BaseModel):
    crm_customer_id: int


@router.post("/assistone/meetings/{meeting_id}/crm-link")
def link_assistone_meeting(
    meeting_id: str,
    payload: CrmLinkRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    customer = db.get(Customer, payload.crm_customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    assert_customer_access(db, current_user, customer)
    data = _assistone_request(
        "POST",
        f"/api/v1/meetings/{meeting_id}/crm-link",
        current_user,
        customer,
        settings,
        json_body={
            "crm_customer_id": payload.crm_customer_id,
            "crm_opportunity_id": customer.opportunity_id,
            "crm_account_name": customer.account_name or customer.customer_name,
            "crm_contact_email": customer.email,
        },
    )
    _record_assistone_access(
        db,
        customer_id=customer.id,
        actor=current_user,
        action="assistone_meeting_linked",
        summary=f"Linked AssistOne meeting {meeting_id} to customer {customer.customer_name} ({customer.email}).",
    )
    return data


@router.get("/customers/{customer_id}/assistone/meetings/{meeting_id}/approved")
def customer_assistone_meeting_approved(
    customer_id: int,
    meeting_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    assert_customer_access(db, current_user, customer)
    data = _assistone_request(
        "GET",
        f"/api/v1/integrations/crm/meetings/{meeting_id}/approved",
        current_user,
        customer,
        settings,
    )
    _record_assistone_access(
        db,
        customer_id=customer.id,
        actor=current_user,
        action="assistone_approved_summary_viewed",
        summary=f"Viewed approved AssistOne summary for meeting {meeting_id}.",
    )
    return data
