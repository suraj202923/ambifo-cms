from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..errors import AssistOneError
from ..models import AuditEvent, CrmSyncQueue, Meeting, SummaryVersion, Transcript
from ..security.service_auth import ServicePrincipal, get_service_principal
from ..services.monitoring import render_prometheus_metrics
from ..services.retention import purge_expired_data

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


def _require_admin(principal: ServicePrincipal) -> None:
    if not principal.is_admin:
        raise AssistOneError("FORBIDDEN", "Admin access required", 403)


def _collect_metrics(db: Session, settings: Settings) -> dict:
    by_status = {row[0]: row[1] for row in db.execute(select(Meeting.status, func.count()).group_by(Meeting.status)).all()}
    return {
        "environment": settings.environment,
        "meetings_total": db.query(Meeting).count(),
        "meetings_by_status": by_status,
        "transcripts_total": db.query(Transcript).count(),
        "summaries_total": db.query(SummaryVersion).count(),
        "sync_queue_pending": db.query(CrmSyncQueue).filter(CrmSyncQueue.status == "queued").count(),
        "sync_queue_failed": db.query(CrmSyncQueue).filter(CrmSyncQueue.status == "failed").count(),
        "audit_events_total": db.query(AuditEvent).count(),
        "capture_blocked_recent": _recent_audit_count(db, "capture_blocked"),
        "capture_failed_recent": _recent_audit_count(db, "capture_failed"),
    }


def _recent_audit_count(db: Session, action: str, minutes: int = 15) -> int:
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).replace(tzinfo=None)
    return (
        db.query(AuditEvent)
        .filter(AuditEvent.action == action, AuditEvent.occurred_at >= cutoff)
        .count()
    )


@router.get("/metrics")
def metrics(
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _require_admin(principal)
    return _collect_metrics(db, settings)


@router.get("/metrics/prometheus")
def prometheus_metrics(
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _require_admin(principal)
    payload = render_prometheus_metrics(_collect_metrics(db, settings))
    return Response(content=payload, media_type="text/plain; version=0.0.4; charset=utf-8")


@router.get("/audits")
def audits(
    limit: int = Query(default=100, ge=1, le=500),
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
):
    _require_admin(principal)
    rows = db.execute(select(AuditEvent).order_by(AuditEvent.occurred_at.desc()).limit(limit)).scalars().all()
    return [
        {
            "id": str(row.id),
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": str(row.entity_id) if row.entity_id else None,
            "actor_user_ref_id": str(row.actor_user_ref_id) if row.actor_user_ref_id else None,
            "metadata": row.metadata_json,
            "occurred_at": row.occurred_at.isoformat() if row.occurred_at else None,
        }
        for row in rows
    ]


@router.post("/retention/purge")
def retention_purge(
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _require_admin(principal)
    result = purge_expired_data(db, settings)
    return result
