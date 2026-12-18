import base64
import hashlib
import secrets
import string

from cryptography.fernet import Fernet, InvalidToken

from ..config import settings


class VaultKeyMismatch(Exception):
    pass


def _fernet() -> Fernet:
    source = settings.password_vault_key or settings.secret_key
    digest = hashlib.sha256(source.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise VaultKeyMismatch("Stored secret cannot be decrypted with the current vault key") from exc


def generate_password(
    length: int = 20,
    upper: bool = True,
    lower: bool = True,
    digits: bool = True,
    symbols: bool = True,
) -> str:
    alphabet = ""
    required: list[str] = []
    if upper:
        alphabet += string.ascii_uppercase
        required.append(secrets.choice(string.ascii_uppercase))
    if lower:
        alphabet += string.ascii_lowercase
        required.append(secrets.choice(string.ascii_lowercase))
    if digits:
        alphabet += string.digits
        required.append(secrets.choice(string.digits))
    if symbols:
        alphabet += "!@#$%^&*()-_=+[]{}?"
        required.append(secrets.choice("!@#$%^&*"))
    if not alphabet:
        alphabet = string.ascii_letters + string.digits
    value = required + [secrets.choice(alphabet) for _ in range(max(0, length - len(required)))]
    secrets.SystemRandom().shuffle(value)
    return "".join(value[:length])
