import asyncio
import random
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from ..config import Settings
from ..errors import AssistOneError, from_graph_error


def _retry_delay(response: httpx.Response | None, attempt: int) -> float:
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                parsed = float(retry_after)
                return max(0.0, min(parsed, 30.0))
            except ValueError:
                try:
                    when = parsedate_to_datetime(retry_after)
                    if when.tzinfo is None:
                        when = when.replace(tzinfo=timezone.utc)
                    return max(0.0, min((when - datetime.now(timezone.utc)).total_seconds(), 30.0))
                except (TypeError, ValueError):
                    pass
    return min(float(2**attempt), 30.0)


async def request_with_retry(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    settings: Settings,
    *,
    token: str | None = None,
    headers: dict[str, str] | None = None,
    data: dict[str, str] | None = None,
    params: dict[str, str] | None = None,
) -> httpx.Response:
    request_headers = dict(headers or {})
    if token:
        request_headers["Authorization"] = f"Bearer {token}"
    last_response: httpx.Response | None = None
    for attempt in range(settings.graph_max_retries):
        try:
            response = await client.request(method, url, headers=request_headers, data=data, params=params, timeout=15.0)
        except (httpx.TimeoutException, httpx.TransportError):
            last_response = None
            if attempt == settings.graph_max_retries - 1:
                raise AssistOneError("UPSTREAM_ERROR", "Microsoft endpoint unreachable", 502) from None
        else:
            last_response = response
            if response.status_code not in {429, 503}:
                return response
            if attempt == settings.graph_max_retries - 1:
                return response
        await asyncio.sleep(_retry_delay(last_response, attempt) + random.uniform(0.0, 0.3))
    raise AssistOneError("UPSTREAM_ERROR", "Microsoft endpoint unavailable after retries", 502)


async def get_http_client() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient() as client:
        yield client


def extract_error_code(response: httpx.Response) -> str | None:
    try:
        body: Any = response.json()
    except ValueError:
        return None
    if not isinstance(body, dict):
        return None
    error = body.get("error")
    if isinstance(error, dict):
        inner = error.get("innerError")
        if isinstance(inner, dict) and isinstance(inner.get("code"), str):
            return inner["code"]
        if isinstance(error.get("code"), str):
            return error["code"]
    elif isinstance(error, str):
        return error
    return None


def raise_for_graph_error(response: httpx.Response) -> None:
    if response.status_code < 400:
        return
    inner_code = extract_error_code(response)
    if inner_code:
        raise from_graph_error(inner_code)
    status = response.status_code if 400 <= response.status_code < 600 else 502
    raise AssistOneError("UPSTREAM_ERROR", "Microsoft API request failed", status)
