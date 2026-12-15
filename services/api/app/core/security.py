"""Token and one-time-password primitives. No passwords exist anywhere in this system."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.core.config import Settings
from app.core.errors import UnauthorizedError


def utc_now() -> datetime:
    return datetime.now(UTC)


def hash_secret(value: str) -> str:
    """Refresh tokens are stored hashed, so a database leak cannot be replayed."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def generate_otp(length: int = 6) -> str:
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def hash_otp(phone: str, code: str, secret: str) -> str:
    message = f"{phone}:{code}".encode()
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_otp(phone: str, code: str, stored_hash: str, secret: str) -> bool:
    return hmac.compare_digest(hash_otp(phone, code, secret), stored_hash)


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def new_family_id() -> str:
    return secrets.token_hex(16)


def create_access_token(settings: Settings, *, user_id: str, roles: list[str]) -> tuple[str, int]:
    ttl = timedelta(minutes=settings.access_token_ttl_minutes)
    now = utc_now()
    payload = {
        "sub": user_id,
        "roles": roles,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + ttl).timestamp()),
        "jti": secrets.token_hex(8),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, int(ttl.total_seconds())


def decode_access_token(settings: Settings, token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Access token expired", code="TOKEN_EXPIRED") from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Access token is not valid", code="TOKEN_INVALID") from exc

    if payload.get("type") != "access":
        raise UnauthorizedError("Access token is not valid", code="TOKEN_INVALID")
    if not payload.get("sub"):
        raise UnauthorizedError("Access token is not valid", code="TOKEN_INVALID")
    return payload


def mask_phone(phone: str) -> str:
    if len(phone) <= 4:
        return "****"
    return f"{phone[:3]}{'*' * (len(phone) - 5)}{phone[-2:]}"
