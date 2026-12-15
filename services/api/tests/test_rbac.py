"""Role guards: the Phase 0 exit criterion."""

from __future__ import annotations

import httpx

from tests.helpers import API, auth_header, login


async def test_customer_cannot_reach_admin_routes(client: httpx.AsyncClient) -> None:
    tokens = await login(client)
    response = await client.get(f"{API}/admin/ping", headers=auth_header(tokens))
    assert response.status_code == 403
    body = response.json()
    assert body["error"]["code"] == "FORBIDDEN"
    assert body["error"]["details"]["required_roles"] == ["admin"]


async def test_admin_role_opens_the_route(client: httpx.AsyncClient) -> None:
    from app.db.ids import parse_object_id
    from app.modules.users.models import User, UserRole

    tokens = await login(client)
    user = await User.get(parse_object_id(tokens["user"]["id"]))
    assert user is not None
    user.roles = [UserRole.CUSTOMER, UserRole.ADMIN]
    await user.save()

    # Roles are read from the database on every request, so the existing access
    # token is enough; no re-login needed.
    response = await client.get(f"{API}/admin/ping", headers=auth_header(tokens))
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert "admin" in body["roles"]

    listing = await client.get(f"{API}/admin/users", headers=auth_header(tokens))
    assert listing.status_code == 200
    assert len(listing.json()) == 1


async def test_demoted_admin_loses_access_at_once(client: httpx.AsyncClient) -> None:
    from app.db.ids import parse_object_id
    from app.modules.users.models import User, UserRole

    tokens = await login(client)
    user = await User.get(parse_object_id(tokens["user"]["id"]))
    assert user is not None
    user.roles = [UserRole.ADMIN]
    await user.save()
    assert (await client.get(f"{API}/admin/ping", headers=auth_header(tokens))).status_code == 200

    user.roles = [UserRole.CUSTOMER]
    await user.save()
    assert (await client.get(f"{API}/admin/ping", headers=auth_header(tokens))).status_code == 403


async def test_blocked_account_is_locked_out(client: httpx.AsyncClient) -> None:
    from app.db.ids import parse_object_id
    from app.modules.users.models import User, UserStatus

    tokens = await login(client)
    user = await User.get(parse_object_id(tokens["user"]["id"]))
    assert user is not None
    user.status = UserStatus.BLOCKED
    await user.save()

    response = await client.get(f"{API}/me", headers=auth_header(tokens))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ACCOUNT_BLOCKED"


async def test_role_is_not_taken_from_the_token_alone(client: httpx.AsyncClient) -> None:
    """A customer token with a hand-edited payload must not become an admin."""
    from app.core.config import get_settings
    from app.core.security import create_access_token
    from app.modules.users.models import User

    tokens = await login(client)
    forged, _ = create_access_token(
        get_settings(), user_id=tokens["user"]["id"], roles=["customer", "admin"]
    )
    response = await client.get(f"{API}/admin/ping", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 403
    assert await User.find().count() == 1
