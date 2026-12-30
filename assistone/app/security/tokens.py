import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from ..config import Settings
from ..errors import AssistOneError


def resolve_fernet_key(settings: Settings) -> bytes:
    if settings.token_encryption_key:
        raw = settings.token_encryption_key.get_secret_value().strip()
    elif settings.environment == "local":
        digest = hashlib.sha256(settings.service_signing_key.get_secret_value().encode("utf-8")).digest()
        raw = base64.urlsafe_b64encode(digest).decode("ascii")
    else:
        raise AssistOneError("CONFIG_ERROR", "Dedicated token encryption key is required", 500)
    try:
        key = base64.urlsafe_b64decode(raw.encode("ascii"))
    except Exception as exc:
        raise AssistOneError("CONFIG_ERROR", "Token encryption key must be a valid Fernet key", 500) from exc
    if len(key) != 32:
        raise AssistOneError("CONFIG_ERROR", "Token encryption key must decode to 32 bytes", 500)
    return raw.encode("ascii")


def encrypt_secret(plaintext: str, settings: Settings) -> str:
    return Fernet(resolve_fernet_key(settings)).encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str, settings: Settings) -> str:
    try:
        return Fernet(resolve_fernet_key(settings)).decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise AssistOneError("TOKEN_DECRYPTION_FAILED", "Stored secret could not be decrypted", 500) from exc
