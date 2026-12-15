"""Auth dependencies: who is calling, and what they are allowed to do."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import RateLimiter
from app.core.security import decode_access_token
from app.db.ids import try_parse_object_id
from app.modules.users.models import User, UserRole, UserStatus

bearer_scheme = HTTPBearer(auto_error=False, description="Access token from /auth/otp/verify")

AuthHeader = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]


async def get_current_user(
    header: AuthHeader,
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    if header is None:
        raise UnauthorizedError(
            "Authentication required",
            code="AUTH_REQUIRED",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(settings, header.credentials)
    user_id = try_parse_object_id(payload["sub"])
    if user_id is None:
        raise UnauthorizedError("Access token is not valid", code="TOKEN_INVALID")
    user = await User.get(user_id)
    if user is None:
        raise UnauthorizedError("Account not found", code="ACCOUNT_NOT_FOUND")
    if user.status != UserStatus.ACTIVE:
        raise ForbiddenError("This account is not active", code="ACCOUNT_BLOCKED")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole) -> Callable[..., object]:
    """Route guard. Roles are read from the database, so a revoked role applies at once."""

    async def dependency(user: CurrentUser) -> User:
        if not set(roles).intersection(user.roles):
            raise ForbiddenError(
                "You do not have access to this resource",
                code="FORBIDDEN",
                details={"required_roles": [r.value for r in roles]},
            )
        return user

    return dependency


def get_limiter(request: Request) -> RateLimiter:
    return request.app.state.limiter


Limiter = Annotated[RateLimiter, Depends(get_limiter)]
