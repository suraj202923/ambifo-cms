import base64
import binascii
import hashlib
import hmac
import secrets
import struct
import time


def generate_totp(secret: str, period: int = 30, digits: int = 6) -> tuple[str, int]:
    cleaned = secret.strip().replace(" ", "").upper()
    padding = (8 - len(cleaned) % 8) % 8
    try:
        key = base64.b32decode(cleaned + "=" * padding, casefold=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid TOTP secret (expected Base32)") from exc
    now = int(time.time())
    counter = now // period
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    code = value % (10**digits)
    return f"{code:0{digits}d}", period - (now % period)


def new_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(10)).decode("ascii").rstrip("=")
