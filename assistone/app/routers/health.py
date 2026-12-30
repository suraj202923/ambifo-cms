from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..errors import AssistOneError

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness() -> dict[str, str]:
    return {"status": "ok", "service": "assistone"}


@router.get("/ready")
def readiness(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise AssistOneError(
            code="DEPENDENCY_UNAVAILABLE",
            message="Database is not reachable",
            status_code=503,
        ) from exc
    return {"status": "ready", "service": "assistone", "environment": settings.environment}
