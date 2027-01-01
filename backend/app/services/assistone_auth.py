import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, status

from ..config import Settings

ASSISTONE_AUDIENCE = "ambifo-crm"
ASSISTONE_ISSUER = "assistone"
CRM_AUDIENCE = "assistone-api"
CRM_ISSUER = "ambifo-crm"
TOKEN_TTL_SECONDS = 300
CLOCK_SKEW_SECONDS = 30


@dataclass(frozen=True)
class AssistOnePrincipal:
    crm_user_id: int
    email: str
    is_admin: bool
    assignee_customer_ids: tuple[int, ...] = ()


def b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def sign_service_jwt(claims: dict[str, Any], key: str, *, audience: str, issuer: str) -> str:
    now = int(time.time())
    payload = {
        "aud": audience,
        "iss": issuer,
        "iat": now,
        "exp": now + TOKEN_TTL_SECONDS,
        **claims,
    }
    header_segment = b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload_segment = b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_segment}.{payload_segment}".encode("ascii")
    signature = hmac.new(key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_segment}.{payload_segment}.{b64url_encode(signature)}"


def verify_service_jwt(token: str, key: str, *, audience: str, issuer: str) -> AssistOnePrincipal:
    parts = token.split(".")
    if len(parts) != 3:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid service token")
    try:
        header = json.loads(b64url_decode(parts[0]))
        payload = json.loads(b64url_decode(parts[1]))
        expected = hmac.new(
            key.encode("utf-8"), f"{parts[0]}.{parts[1]}".encode("ascii"), hashlib.sha256
        ).digest()
        actual = b64url_decode(parts[2])
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid service token") from exc

    if header.get("alg") != "HS256" or not hmac.compare_digest(expected, actual):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid service token signature")
    now = int(time.time())
    exp = payload.get("exp")
    iat = payload.get("iat")
    if not isinstance(exp, (int, float)) or now > exp + CLOCK_SKEW_SECONDS:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Service token expired")
    if not isinstance(iat, (int, float)) or iat > now + CLOCK_SKEW_SECONDS:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Service token not yet valid")
    if payload.get("aud") != audience or payload.get("iss") != issuer:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid service token scope")
    crm_user_id = payload.get("crm_user_id")
    email = payload.get("email")
    is_admin = payload.get("is_admin")
    assignees = payload.get("assignee_customer_ids", [])
    if not isinstance(crm_user_id, int) or not isinstance(email, str) or not isinstance(is_admin, bool):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid service token claims")
    if not isinstance(assignees, list) or not all(isinstance(item, int) for item in assignees):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid assignee claims")
    return AssistOnePrincipal(
        crm_user_id=crm_user_id,
        email=email.lower(),
        is_admin=is_admin,
        assignee_customer_ids=tuple(assignees),
    )


def verify_assistone_service_token(authorization: str | None, settings: Settings) -> AssistOnePrincipal:
    key = settings.assistone_service_signing_key
    if not key or len(key) < 32:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="AssistOne integration not configured")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing service token")
    return verify_service_jwt(
        authorization[7:].strip(),
        key,
        audience=ASSISTONE_AUDIENCE,
        issuer=ASSISTONE_ISSUER,
    )


def crm_service_token(claims: dict[str, Any], settings: Settings) -> str | None:
    key = settings.assistone_api_signing_key
    if not key or len(key) < 32 or not settings.assistone_api_url:
        return None
    return sign_service_jwt(claims, key, audience=CRM_AUDIENCE, issuer=CRM_ISSUER)
