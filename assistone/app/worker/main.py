import asyncio
import time

import httpx

from ..config import Settings, get_settings
from ..database import build_engine, build_session_factory
from ..logging import (
    bind_trace_id,
    configure_logging,
    get_logger,
    log_event,
    new_trace_id,
    reset_trace_id,
)
from ..services.capture import run_capture_tick

logger = get_logger("assistone.worker")


async def _run_tick(settings: Settings) -> dict[str, int]:
    engine = build_engine(settings)
    factory = build_session_factory(engine)
    try:
        async with httpx.AsyncClient() as client:
            with factory() as db:
                return await run_capture_tick(db, settings, client)
    finally:
        engine.dispose()


def run_tick(settings: Settings) -> int:
    result = asyncio.run(_run_tick(settings))
    log_event(
        logger,
        20,
        "worker_tick",
        environment=settings.environment,
        poll_interval_seconds=settings.capture_poll_interval_seconds,
        **result,
    )
    return result["processed"]


def main() -> None:
    settings = get_settings()
    configure_logging(settings)
    log_event(logger, 20, "worker_started", environment=settings.environment)
    try:
        while True:
            token = bind_trace_id(new_trace_id())
            try:
                run_tick(settings)
            finally:
                reset_trace_id(token)
            time.sleep(settings.capture_poll_interval_seconds)
    except KeyboardInterrupt:
        log_event(logger, 20, "worker_stopped", environment=settings.environment)


if __name__ == "__main__":
    main()
