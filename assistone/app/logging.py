import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any, Mapping
from uuid import uuid4

from .config import Settings

trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)

SENSITIVE_KEYS = frozenset(
    {
        "access_token",
        "refresh_token",
        "access_token_enc",
        "refresh_token_enc",
        "client_secret",
        "signing_key",
        "encryption_key",
        "password",
        "authorization",
        "cookie",
        "transcript_text",
        "summary_text",
    }
)


def new_trace_id() -> str:
    return str(uuid4())


def bind_trace_id(trace_id: str) -> Any:
    return trace_id_var.set(trace_id)


def reset_trace_id(token: Any) -> None:
    trace_id_var.reset(token)


def sanitize_fields(fields: Mapping[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in fields.items():
        if key.lower() in SENSITIVE_KEYS:
            continue
        if isinstance(value, Mapping):
            cleaned[key] = sanitize_fields(value)
        elif isinstance(value, (list, tuple)):
            cleaned[key] = [sanitize_fields(item) if isinstance(item, Mapping) else item for item in value]
        else:
            cleaned[key] = value
    return cleaned


class StructuredFormatter(logging.Formatter):
    def __init__(self, json_output: bool = True) -> None:
        super().__init__()
        self.json_output = json_output

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "trace_id": trace_id_var.get(),
        }
        extra = sanitize_fields(getattr(record, "extra_fields", {}))
        payload.update(extra)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        if self.json_output:
            return json.dumps(payload, default=str, ensure_ascii=False)
        suffix = " ".join(f"{key}={value}" for key, value in extra.items())
        return f"{payload['timestamp']} {payload['level']} [{payload['logger']}] {payload['message']} {suffix}".rstrip()


def configure_logging(settings: Settings) -> None:
    root = logging.getLogger()
    root.setLevel(getattr(logging, settings.log_level))
    for handler in list(root.handlers):
        root.removeHandler(handler)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredFormatter(json_output=settings.log_json))
    root.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.addHandler(logging.NullHandler())
    return logger


def log_event(logger: logging.Logger, level: int, message: str, **fields: Any) -> None:
    logger.log(level, message, extra={"extra_fields": fields})
