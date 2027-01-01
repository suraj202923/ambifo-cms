from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models.assistone_integration import CrmTask
from ..models.crm import Customer, OpportunityHistory
from ..models.user import User


def assert_customer_access(
    db: Session,
    user: User,
    customer: Customer,
    assignee_customer_ids: tuple[int, ...] = (),
) -> None:
    if user.is_admin:
        return
    if customer.assign_to_user_id == user.id or customer.id in assignee_customer_ids:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customer access denied")


def task_out(task: CrmTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "customer_id": task.customer_id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "owner_user_id": task.owner_user_id,
        "due_at": task.due_at.isoformat() + "Z" if task.due_at else None,
        "source": task.source,
        "source_meeting_id": task.source_meeting_id,
        "source_version_id": task.source_version_id,
        "source_action_item_id": task.source_action_item_id,
        "idempotency_key": task.idempotency_key,
        "approved_by": task.approved_by,
        "created_by": task.created_by,
        "created_at": task.created_at.isoformat() if task.created_at else None,
    }


def parse_due_at(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid due_at") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).replace(tzinfo=None)


def resolve_owner(db: Session, email: str | None) -> int | None:
    if not email or "@" not in email:
        return None
    user = db.query(User).filter(User.email.ilike(email.strip())).first()
    return user.id if user else None


def apply_assistone_sync(
    db: Session,
    *,
    customer: Customer,
    actor: User,
    source_meeting_id: str | None,
    summary_version_id: str | None,
    summary_text: str | None,
    action_items: list[dict[str, Any]],
) -> dict[str, Any]:
    results: dict[str, dict[str, Any]] = {}
    if summary_text and summary_version_id:
        prefix = f"[AssistOne {summary_version_id}] "
        existing_history = (
            db.query(OpportunityHistory)
            .filter(OpportunityHistory.customer_id == customer.id, OpportunityHistory.tag_name == "meeting")
            .order_by(OpportunityHistory.id.desc())
            .limit(200)
            .all()
        )
        if not any((row.changes_summary or "").startswith(prefix) for row in existing_history):
            db.add(
                OpportunityHistory(
                    customer_id=customer.id,
                    changed_by=f"AssistOne:{actor.username}",
                    action="assistone_summary",
                    tag_name="meeting",
                    changes_summary=f"{prefix}{summary_text[:6000]}",
                    created_at=datetime.now(timezone.utc).replace(tzinfo=None),
                )
            )
            db.flush()

    for item in action_items:
        key = str(item.get("idempotency_key") or "").strip()
        title = str(item.get("title") or "").strip()
        if not key or not title:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid action item")
        existing = db.query(CrmTask).filter(CrmTask.idempotency_key == key).first()
        if existing:
            results[key] = {"task_id": existing.id, "created": False}
            continue
        action_item_id = key.split("action_item:", 1)[1] if key.startswith("action_item:") else None
        task = CrmTask(
            customer_id=customer.id,
            title=title[:512],
            description=(item.get("description") or None),
            due_at=parse_due_at(item.get("due_at")),
            owner_user_id=resolve_owner(db, item.get("owner_email")),
            source="assistone",
            source_meeting_id=source_meeting_id,
            source_version_id=summary_version_id,
            source_action_item_id=action_item_id,
            idempotency_key=key,
            approved_by=str(actor.id),
            created_by=actor.id,
        )
        try:
            with db.begin_nested():
                db.add(task)
                db.flush()
        except IntegrityError:
            existing = db.query(CrmTask).filter(CrmTask.idempotency_key == key).first()
            results[key] = {"task_id": existing.id if existing else None, "created": False}
            continue
        results[key] = {"task_id": task.id, "created": True}

    db.commit()
    return {
        "crm_customer_id": customer.id,
        "summary_recorded": bool(summary_text and summary_version_id),
        "results": results,
    }
