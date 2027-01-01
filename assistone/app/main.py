from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings, get_settings
from .errors import register_exception_handlers
from .logging import (
    bind_trace_id,
    configure_logging,
    get_logger,
    log_event,
    new_trace_id,
    reset_trace_id,
)
from .routers import admin, connections, health, integrations, meetings

logger = get_logger("assistone.api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    configure_logging(settings)
    log_event(logger, 20, "service_started", environment=settings.environment)
    try:
        yield
    finally:
        log_event(logger, 20, "service_stopped", environment=settings.environment)


def create_app(settings: Settings | None = None) -> FastAPI:
    active = settings or get_settings()
    configure_logging(active)
    app = FastAPI(title="AssistOne", version="0.1.0", lifespan=lifespan)
    app.state.settings = active
    app.add_middleware(
        CORSMiddleware,
        allow_origins=active.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Trace-Id"],
    )

    @app.middleware("http")
    async def trace_middleware(request: Request, call_next):
        trace_id = request.headers.get("X-Trace-Id") or new_trace_id()
        token = bind_trace_id(trace_id)
        try:
            response = await call_next(request)
            response.headers["X-Trace-Id"] = trace_id
            return response
        finally:
            reset_trace_id(token)

    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(connections.router)
    app.include_router(meetings.router)
    app.include_router(integrations.router)
    app.include_router(admin.router)
    app.include_router(connections.ui_router)
    return app


app = create_app()
