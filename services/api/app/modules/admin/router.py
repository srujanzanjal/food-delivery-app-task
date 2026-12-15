"""Admin-only probe.

This is the Phase 0 proof that role guards work end to end: a customer token
gets 403 here, an admin token gets 200. Real admin routes arrive in Phase 6.
"""

from __future__ import annotations

from typing import Annotated

from beanie import SortDirection
from fastapi import APIRouter, Depends

from app.modules.auth.deps import require_roles
from app.modules.users.models import User, UserOut, UserRole, to_user_out

router = APIRouter(prefix="/admin", tags=["admin"])

AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]


@router.get("/ping", response_model=dict)
async def admin_ping(user: AdminUser) -> dict[str, object]:
    return {
        "ok": True,
        "message": "admin role verified",
        "user": to_user_out(user).model_dump(mode="json"),
        "roles": user.role_values,
    }


@router.get("/users", response_model=list[UserOut])
async def list_users(user: AdminUser) -> list[UserOut]:
    users = await User.find().sort(("created_at", SortDirection.DESCENDING)).limit(50).to_list()
    return [to_user_out(u) for u in users]
