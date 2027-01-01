from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..errors import AssistOneError
from ..models import AuditEvent, CrmSyncQueue, Meeting, SummaryVersion, Transcript
from ..security.service_auth import ServicePrincipal, get_service_principal
from ..services.retention import purge_expired_data

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


def _require_admin(principal: ServicePrincipal) -> None:
    if not principal.is_admin:
        raise AssistOneError("FORBIDDEN", "Admin access required", 403)


@router.get("/metrics")
def metrics(
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _require_admin(principal)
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
    }


@router.post("/retention/purge")
def retention_purge(
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _require_admin(principal)
    return purge_expired_data(db, settings)
