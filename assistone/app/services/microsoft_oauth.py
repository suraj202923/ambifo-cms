import hashlib
import secrets
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from ..config import Settings
from ..errors import AssistOneError
from ..logging import get_logger, log_event
from ..security.service_auth import b64url_encode
from .http import raise_for_graph_error, request_with_retry

logger = get_logger("assistone.oauth")


@dataclass(frozen=True)
class AuthorizationRequest:
    state: str
    code_verifier: str
    redirect_uri: str
    url: str


@dataclass(frozen=True)
class OAuthTokenSet:
    access_token: str
    refresh_token: str | None
    expires_in: int
    scope: str
    expires_at: float


def build_authorize_url(settings: Settings) -> AuthorizationRequest:
    if not settings.oauth_client_id:
        raise AssistOneError("CONFIG_ERROR", "Microsoft Entra client ID is not configured", 503)
    state = secrets.token_urlsafe(32)
    code_verifier = secrets.token_urlsafe(64)
    challenge = b64url_encode(hashlib.sha256(code_verifier.encode("ascii")).digest())
    params = {
        "client_id": settings.oauth_client_id,
        "response_type": "code",
        "redirect_uri": settings.oauth_redirect_uri,
        "response_mode": "query",
        "scope": " ".join(settings.oauth_scopes),
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    url = f"{settings.oauth_authority.rstrip('/')}/oauth2/v2.0/authorize?{urlencode(params)}"
    return AuthorizationRequest(
        state=state,
        code_verifier=code_verifier,
        redirect_uri=settings.oauth_redirect_uri,
        url=url,
    )


async def _token_request(
    settings: Settings,
    data: dict[str, str],
    client: httpx.AsyncClient,
) -> OAuthTokenSet:
    url = f"{settings.oauth_authority.rstrip('/')}/oauth2/v2.0/token"
    form = {
        "client_id": settings.oauth_client_id,
        **data,
    }
    if settings.oauth_client_secret:
        form["client_secret"] = settings.oauth_client_secret.get_secret_value()
    response = await request_with_retry(client, "POST", url, settings, data=form)
    raise_for_graph_error(response)
    try:
        payload = response.json()
    except ValueError as exc:
        raise AssistOneError("UPSTREAM_ERROR", "Invalid token response from Entra ID", 502) from exc
    access_token = payload.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise AssistOneError("UPSTREAM_ERROR", "Entra ID response missing access token", 502)
    expires_in = payload.get("expires_in", 3600)
    if not isinstance(expires_in, (int, float)):
        expires_in = 3600
    return OAuthTokenSet(
        access_token=access_token,
        refresh_token=payload.get("refresh_token"),
        expires_in=int(expires_in),
        scope=str(payload.get("scope", " ".join(settings.oauth_scopes))),
        expires_at=time.time() + int(expires_in),
    )


async def exchange_code(
    settings: Settings,
    code: str,
    code_verifier: str,
    redirect_uri: str,
    client: httpx.AsyncClient,
) -> OAuthTokenSet:
    return await _token_request(
        settings,
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier,
        },
        client,
    )


async def refresh_access_token(
    settings: Settings,
    refresh_token: str,
    client: httpx.AsyncClient,
) -> OAuthTokenSet:
    return await _token_request(
        settings,
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "scope": " ".join(settings.oauth_scopes),
        },
        client,
    )


async def get_me(
    settings: Settings,
    access_token: str,
    client: httpx.AsyncClient,
) -> dict[str, object]:
    url = f"{settings.graph_base_url.rstrip('/')}/me?$select=id,mail,userPrincipalName,displayName"
    response = await request_with_retry(client, "GET", url, settings, token=access_token)
    raise_for_graph_error(response)
    try:
        payload = response.json()
    except ValueError as exc:
        raise AssistOneError("UPSTREAM_ERROR", "Invalid /me response from Graph", 502) from exc
    if not isinstance(payload, dict):
        raise AssistOneError("UPSTREAM_ERROR", "Invalid /me response from Graph", 502)
    return payload


def revoke_best_effort() -> bool:
    log_event(
        logger,
        20,
        "refresh_token_revocation_unsupported_by_entra_v2",
        action="local_token_delete_only",
    )
    return False


def state_is_valid(expires_at: float) -> bool:
    return time.time() <= expires_at
