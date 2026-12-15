"""Authentication rules: phone OTP in, rotating refresh tokens out.

Design notes that the tests pin down:

- The OTP is stored as an HMAC of phone plus code, never in clear text.
- A correct code is single use. A wrong code burns one attempt.
- Refresh tokens rotate on every use. Presenting an already rotated token is
  treated as theft and revokes the whole token family.
"""

from __future__ import annotations

import re
from datetime import timedelta

from beanie import SortDirection

from app.core.config import Settings
from app.core.errors import AppError, ForbiddenError, UnauthorizedError
from app.core.logging import get_logger
from app.core.rate_limit import RateLimiter
from app.core.security import (
    create_access_token,
    generate_otp,
    hash_otp,
    hash_secret,
    mask_phone,
    new_family_id,
    new_refresh_token,
    utc_now,
    verify_otp,
)
from app.db.ids import try_parse_object_id
from app.modules.auth.models import OtpRequest, Session
from app.modules.users.models import User, UserRole, UserStatus

log = get_logger(__name__)

PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")


def normalize_phone(raw: str) -> str:
    """Accept local Indian numbers and store E.164."""
    cleaned = re.sub(r"[^\d+]", "", raw.strip())
    digits = cleaned[1:] if cleaned.startswith("+") else cleaned
    if not digits.isdigit():
        raise AppError("Enter a valid phone number", code="INVALID_PHONE", status_code=422)
    if len(digits) == 10:
        digits = f"91{digits}"
    phone = f"+{digits}"
    if not PHONE_PATTERN.match(phone):
        raise AppError("Enter a valid phone number", code="INVALID_PHONE", status_code=422)
    return phone


async def _guard(limiter: RateLimiter, *, key: str, limit: int, window: int) -> None:
    result = await limiter.hit(key, limit=limit, window_seconds=window)
    if not result.allowed:
        raise AppError(
            "Too many requests, try again shortly",
            code="RATE_LIMITED",
            status_code=429,
            details={"retry_after": result.retry_after},
            headers={"Retry-After": str(result.retry_after)},
        )


async def request_otp(
    settings: Settings,
    phone_in: str,
    request_ip: str | None,
    limiter: RateLimiter,
    limit_window: int = 3600,
) -> dict[str, object]:
    phone = normalize_phone(phone_in)

    await _guard(
        limiter,
        key=f"otp:phone:{phone}",
        limit=settings.otp_max_per_phone_per_hour,
        window=limit_window,
    )
    if request_ip:
        await _guard(
            limiter,
            key=f"otp:ip:{request_ip}",
            limit=settings.otp_max_per_ip_per_hour,
            window=limit_window,
        )

    code = generate_otp()
    expires_at = utc_now() + timedelta(seconds=settings.otp_ttl_seconds)
    await OtpRequest(
        phone=phone,
        code_hash=hash_otp(phone, code, settings.otp_secret),
        expires_at=expires_at,
        requested_ip=request_ip,
    ).insert()

    log.info("otp_issued", phone=mask_phone(phone))
    resend_after = max(30, limit_window // max(1, settings.otp_max_per_phone_per_hour))
    return {
        "phone": phone,
        "expires_in": settings.otp_ttl_seconds,
        "resend_after": resend_after,
        "dev_code": code if settings.echo_otp else None,
    }


async def verify_otp_code(
    settings: Settings,
    phone_in: str,
    code: str,
    device: str | None,
) -> tuple[User, str, str, int]:
    phone = normalize_phone(phone_in)
    recent = (
        await OtpRequest.find(OtpRequest.phone == phone, OtpRequest.consumed == False)  # noqa: E712
        # _id is the tie-breaker: Mongo stores created_at at millisecond precision,
        # and two codes issued in the same millisecond must still resolve newest-first.
        .sort([("created_at", SortDirection.DESCENDING), ("_id", SortDirection.DESCENDING)])
        .limit(1)
        .to_list()
    )
    otp = recent[0] if recent else None
    if otp is None:
        raise AppError(
            "Request a new code", code="OTP_NOT_FOUND", status_code=400, details={"phone": phone}
        )
    if otp.expires_at <= utc_now():
        raise AppError(
            "That code has expired, request a new one", code="OTP_EXPIRED", status_code=400
        )
    if otp.attempts >= settings.otp_max_attempts:
        raise AppError(
            "Too many wrong attempts, request a new code",
            code="OTP_TOO_MANY_ATTEMPTS",
            status_code=429,
        )

    if not verify_otp(phone, code, otp.code_hash, settings.otp_secret):
        otp.attempts += 1
        await otp.save()
        remaining = max(0, settings.otp_max_attempts - otp.attempts)
        raise AppError(
            "That code is not right",
            code="OTP_INVALID",
            status_code=400,
            details={"attempts_remaining": remaining},
        )

    otp.consumed = True
    await otp.save()

    user = await User.find_one(User.phone == phone)
    if user is None:
        user = User(phone=phone, roles=[UserRole.CUSTOMER])
        await user.insert()
        log.info("user_created", user_id=str(user.id))
    if user.status != UserStatus.ACTIVE:
        raise ForbiddenError("This account is not active", code="ACCOUNT_BLOCKED")

    _, issued = await _issue_session(settings, user, device=device)
    access_token, expires_in = create_access_token(
        settings, user_id=str(user.id), roles=user.role_values
    )
    log.info("login", user_id=str(user.id))
    return user, access_token, issued, expires_in


async def rotate_session(settings: Settings, token: str) -> tuple[User, str, str, int]:
    session = await Session.find_one(Session.refresh_hash == hash_secret(token))
    if session is None:
        raise UnauthorizedError("Session not recognised", code="SESSION_INVALID")

    if session.revoked:
        # Either a logout or a rotated token being replayed. Replay means the
        # token leaked, so the whole family dies.
        if session.revoked_reason == "rotated":
            await _revoke_family(session.family_id, reason="reuse_detected")
            log.warning("refresh_reuse_detected", family_id=session.family_id)
        raise UnauthorizedError("Session is no longer valid", code="SESSION_REVOKED")

    if session.expires_at <= utc_now():
        raise UnauthorizedError("Session expired, sign in again", code="SESSION_EXPIRED")

    user_id = try_parse_object_id(session.user_id)
    user = await User.get(user_id) if user_id else None
    if user is None:
        raise UnauthorizedError("Account not found", code="ACCOUNT_NOT_FOUND")
    if user.status != UserStatus.ACTIVE:
        raise ForbiddenError("This account is not active", code="ACCOUNT_BLOCKED")

    session.revoked = True
    session.revoked_reason = "rotated"
    session.rotated_at = utc_now()
    await session.save()

    _, issued = await _issue_session(
        settings, user, device=session.device, family_id=session.family_id
    )
    access_token, expires_in = create_access_token(
        settings, user_id=str(user.id), roles=user.role_values
    )
    return user, access_token, issued, expires_in


async def revoke(token: str, *, all_devices: bool = False) -> int:
    session = await Session.find_one(Session.refresh_hash == hash_secret(token))
    if session is None:
        return 0
    if all_devices:
        return await _revoke_family(session.family_id, reason="logout_all")
    if session.revoked:
        return 0
    session.revoked = True
    session.revoked_reason = "logout"
    await session.save()
    return 1


async def _revoke_family(family_id: str, *, reason: str) -> int:
    sessions = await Session.find(
        Session.family_id == family_id,
        Session.revoked == False,  # noqa: E712
    ).to_list()
    for session in sessions:
        session.revoked = True
        session.revoked_reason = reason
        await session.save()
    return len(sessions)


async def _issue_session(
    settings: Settings,
    user: User,
    *,
    device: str | None,
    family_id: str | None = None,
) -> tuple[Session, str]:
    issued = new_refresh_token()
    session = Session(
        user_id=str(user.id),
        family_id=family_id or new_family_id(),
        refresh_hash=hash_secret(issued),
        device=device,
        expires_at=utc_now() + timedelta(days=settings.refresh_token_ttl_days),
    )
    await session.insert()
    return session, issued
