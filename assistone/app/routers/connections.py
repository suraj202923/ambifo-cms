from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..errors import AssistOneError
from ..security.service_auth import ServicePrincipal, get_service_principal
from ..services.connections import (
    complete_oauth_callback,
    create_authorization_state,
    disconnect,
    get_connection_status,
    sync_calendar,
)
from ..services.http import get_http_client

router = APIRouter(prefix="/api/v1")
ui_router = APIRouter(include_in_schema=False)

STATIC_UI = Path(__file__).resolve().parent.parent / "static" / "connection.html"


@router.get("/connections/microsoft/auth-url")
def microsoft_auth_url(
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    request = create_authorization_state(db, settings, principal)
    return {
        "authorization_url": request.url,
        "expires_in_seconds": settings.oauth_state_ttl_seconds,
    }


@router.get("/connections/microsoft/callback")
async def microsoft_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    client: httpx.AsyncClient = Depends(get_http_client),
) -> RedirectResponse:
    if error:
        return RedirectResponse(f"{settings.ui_redirect_url.rstrip('/')}?error={error}", status_code=302)
    if not code or not state:
        raise AssistOneError("INVALID_INPUT", "Missing OAuth code or state", 400)
    target_url = await complete_oauth_callback(db, settings, code, state, client)
    return RedirectResponse(target_url, status_code=302)


@router.get("/connections/microsoft/status")
def microsoft_status(
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return get_connection_status(db, settings, principal)


@router.post("/connections/microsoft/disconnect")
def microsoft_disconnect(
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    disconnect(db, principal)
    return {"status": "revoked"}


@router.post("/connections/microsoft/sync")
async def microsoft_sync(
    principal: ServicePrincipal = Depends(get_service_principal),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    client: httpx.AsyncClient = Depends(get_http_client),
) -> dict[str, int]:
    return await sync_calendar(db, settings, principal, client)


@ui_router.get("/ui/connection", response_class=HTMLResponse)
def connection_ui() -> HTMLResponse:
    return HTMLResponse(content=STATIC_UI.read_text(encoding="utf-8"))
