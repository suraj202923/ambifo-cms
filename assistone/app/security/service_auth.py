import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Header

from ..config import Settings, get_settings
from ..errors import AssistOneError

AUDIENCE = "assistone-api"
ISSUER = "ambifo-crm"


@dataclass(frozen=True)
class ServicePrincipal:
    crm_user_id: int
    email: str
    is_admin: bool
    assignee_customer_ids: tuple[int, ...] = ()


def b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def sign_service_jwt(claims: dict[str, Any], key: str, ttl_seconds: int = 300) -> str:
    now = int(time.time())
    payload = {
        "aud": AUDIENCE,
        "iss": ISSUER,
        "iat": now,
        "exp": now + ttl_seconds,
        **claims,
    }
    header_segment = b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload_segment = b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_segment}.{payload_segment}".encode("ascii")
    signature = hmac.new(key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_segment}.{payload_segment}.{b64url_encode(signature)}"


def verify_service_jwt(token: str, settings: Settings) -> ServicePrincipal:
    parts = token.split(".")
    if len(parts) != 3:
        raise AssistOneError("UNAUTHORIZED", "Invalid service token", 401)
    try:
        header = json.loads(b64url_decode(parts[0]))
        payload = json.loads(b64url_decode(parts[1]))
        expected = hmac.new(
            settings.service_signing_key.get_secret_value().encode("utf-8"),
            f"{parts[0]}.{parts[1]}".encode("ascii"),
            hashlib.sha256,
        ).digest()
        actual = b64url_decode(parts[2])
    except Exception as exc:
        raise AssistOneError("UNAUTHORIZED", "Invalid service token", 401) from exc

    if header.get("alg") != "HS256" or not hmac.compare_digest(expected, actual):
        raise AssistOneError("UNAUTHORIZED", "Invalid service token signature", 401)
    now = int(time.time())
    skew = settings.service_jwt_clock_skew_seconds
    exp = payload.get("exp")
    iat = payload.get("iat")
    if not isinstance(exp, (int, float)) or now > exp + skew:
        raise AssistOneError("UNAUTHORIZED", "Service token expired", 401)
    if not isinstance(iat, (int, float)) or iat > now + skew:
        raise AssistOneError("UNAUTHORIZED", "Service token not yet valid", 401)
    if payload.get("aud") != AUDIENCE or payload.get("iss") != ISSUER:
        raise AssistOneError("UNAUTHORIZED", "Invalid service token audience or issuer", 401)
    crm_user_id = payload.get("crm_user_id")
    email = payload.get("email")
    is_admin = payload.get("is_admin")
    assignees = payload.get("assignee_customer_ids", [])
    if not isinstance(crm_user_id, int) or not isinstance(email, str) or not isinstance(is_admin, bool):
        raise AssistOneError("UNAUTHORIZED", "Invalid service token claims", 401)
    if not isinstance(assignees, list) or not all(isinstance(item, int) for item in assignees):
        raise AssistOneError("UNAUTHORIZED", "Invalid assignee claims", 401)
    return ServicePrincipal(
        crm_user_id=crm_user_id,
        email=email.lower(),
        is_admin=is_admin,
        assignee_customer_ids=tuple(assignees),
    )


def get_service_principal(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> ServicePrincipal:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AssistOneError("UNAUTHORIZED", "Missing bearer token", 401)
    return verify_service_jwt(authorization[7:].strip(), settings)
