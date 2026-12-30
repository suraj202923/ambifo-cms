from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .logging import get_logger, trace_id_var

logger = get_logger("assistone.errors")

GRAPH_ERROR_MAP: dict[str, tuple[int, str, str]] = {
    "GraphAccessToTranscriptsDisabled": (
        403,
        "CAPTURE_BLOCKED",
        "Tenant administrator must enable Microsoft Graph transcript access.",
    ),
    "SpeakerAttributionNotAllowed": (
        409,
        "SPEAKER_ATTRIBUTION_DENIED",
        "Speaker attribution is disabled; retry with the unattributed transcript format.",
    ),
    "No application access policy found for this app": (
        403,
        "CAPTURE_BLOCKED",
        "Tenant administrator must configure a Microsoft Teams application access policy.",
    ),
    "invalid_grant": (
        401,
        "CONSENT_ERROR",
        "Microsoft authorization was revoked or is no longer valid; reconnect the account.",
    ),
}


class AssistOneError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        inner_code: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.inner_code = inner_code


def from_graph_error(inner_code: str, fallback_message: str = "Microsoft Graph request failed") -> AssistOneError:
    status_code, code, message = GRAPH_ERROR_MAP.get(
        inner_code,
        (502, "UPSTREAM_ERROR", fallback_message),
    )
    return AssistOneError(code=code, message=message, status_code=status_code, inner_code=inner_code)


def error_response(request: Request, status_code: int, code: str, message: str, inner_code: str | None = None) -> JSONResponse:
    body: dict[str, Any] = {
        "error": {
            "code": code,
            "inner_code": inner_code,
            "message": message,
            "trace_id": trace_id_var.get(),
        }
    }
    return JSONResponse(status_code=status_code, content=body, headers={"X-Trace-Id": trace_id_var.get() or ""})


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AssistOneError)
    async def handle_assistone_error(request: Request, exc: AssistOneError) -> JSONResponse:
        return error_response(request, exc.status_code, exc.code, exc.message, exc.inner_code)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(request, 400, "INVALID_INPUT", "Request validation failed")

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
        return error_response(request, exc.status_code, code, str(exc.detail))
