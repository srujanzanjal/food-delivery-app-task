"""Admin: zones, approvals, publish rules and role guards."""

from __future__ import annotations

import httpx

from app.modules.catalog.models import RestaurantStatus
from tests.factories import INSIDE, create_restaurant, create_user, create_zone
from tests.helpers import API, auth_header, login
from tests.test_partner_flow import admin_tokens

ZONE_PAYLOAD = {
    "city": "Pune",
    "name": "Kothrud",
    "boundary_points": [
        [73.7800, 18.4900],
        [73.8400, 18.4900],
        [73.8400, 18.5300],
        [73.7800, 18.5300],
    ],
    "center_latitude": 18.5074,
    "center_longitude": 73.8077,
}


async def test_admin_routes_reject_customers(client: httpx.AsyncClient) -> None:
    tokens = await login(client, "9666666666")
    for path in ("/admin/restaurants", "/admin/zones"):
        response = await client.get(f"{API}{path}", headers=auth_header(tokens))
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"


async def test_create_zone_and_see_it_serviceable(client: httpx.AsyncClient) -> None:
    admin = await admin_tokens(client)
    created = await client.post(f"{API}/admin/zones", headers=auth_header(admin), json=ZONE_PAYLOAD)
    assert created.status_code == 201, created.text
    assert created.json()["name"] == "Kothrud"

    inside_kothrud = await client.get(
        f"{API}/serviceability/check", params={"lat": 18.5074, "lng": 73.8077}
    )
    assert inside_kothrud.json()["serviceable"] is True

    outside = await client.get(
        f"{API}/serviceability/check", params={"lat": INSIDE[0], "lng": INSIDE[1]}
    )
    assert outside.json()["serviceable"] is False


async def test_zone_fees_can_be_changed(client: httpx.AsyncClient) -> None:
    admin = await admin_tokens(client)
    created = await client.post(f"{API}/admin/zones", headers=auth_header(admin), json=ZONE_PAYLOAD)
    zone_id = created.json()["id"]

    patched = await client.patch(
        f"{API}/admin/zones/{zone_id}",
        headers=auth_header(admin),
        json={"base_delivery_fee_paise": 3500, "per_km_fee_paise": 900, "active": False},
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["base_delivery_fee_paise"] == 3500
    assert body["per_km_fee_paise"] == 900

    serviceable = await client.get(
        f"{API}/serviceability/check", params={"lat": 18.5074, "lng": 73.8077}
    )
    assert serviceable.json()["serviceable"] is False


async def test_degenerate_polygon_is_refused(client: httpx.AsyncClient) -> None:
    admin = await admin_tokens(client)
    bad = {**ZONE_PAYLOAD, "boundary_points": [[73.8, 18.5], [73.81, 18.51]]}
    response = await client.post(f"{API}/admin/zones", headers=auth_header(admin), json=bad)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_approve_twice_is_a_conflict(client: httpx.AsyncClient) -> None:
    admin = await admin_tokens(client)
    owner = await create_user(phone="9777777777")
    zone = await create_zone()
    restaurant = await create_restaurant(
        owner=owner, zone=zone, status=RestaurantStatus.APPLIED, slug="pending-place"
    )

    first = await client.post(
        f"{API}/admin/restaurants/{restaurant.id}/approve", headers=auth_header(admin), json={}
    )
    assert first.status_code == 200

    second = await client.post(
        f"{API}/admin/restaurants/{restaurant.id}/approve", headers=auth_header(admin), json={}
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "INVALID_TRANSITION"


async def test_publish_needs_a_zone(client: httpx.AsyncClient) -> None:
    admin = await admin_tokens(client)
    owner = await create_user(phone="9777777778")
    restaurant = await create_restaurant(
        owner=owner,
        zone=None,
        status=RestaurantStatus.APPROVED,
        slug="zoneless-place",
    )

    response = await client.post(
        f"{API}/admin/restaurants/{restaurant.id}/publish", headers=auth_header(admin)
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ZONE_REQUIRED"


async def test_admin_can_pause_a_live_vendor(client: httpx.AsyncClient) -> None:
    admin = await admin_tokens(client)
    owner = await create_user(phone="9777777779")
    zone = await create_zone()
    restaurant = await create_restaurant(owner=owner, zone=zone, slug="live-place")

    paused = await client.patch(
        f"{API}/admin/restaurants/{restaurant.id}",
        headers=auth_header(admin),
        json={"pause": True},
    )
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"

    feed = await client.get(f"{API}/restaurants", params={"lat": INSIDE[0], "lng": INSIDE[1]})
    assert "live-place" not in [card["slug"] for card in feed.json()["restaurants"]]


async def test_pending_list_for_the_console(client: httpx.AsyncClient) -> None:
    admin = await admin_tokens(client)
    owner = await create_user(phone="+919777777780")
    await create_restaurant(
        owner=owner, zone=None, status=RestaurantStatus.APPLIED, slug="waiting-place"
    )

    response = await client.get(
        f"{API}/admin/restaurants", headers=auth_header(admin), params={"status": "applied"}
    )
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["slug"] == "waiting-place"
    assert rows[0]["owner_phone"] == "+919777777780"
    assert rows[0]["menu_item_count"] == 0


async def test_unknown_status_filter_is_refused(client: httpx.AsyncClient) -> None:
    admin = await admin_tokens(client)
    response = await client.get(
        f"{API}/admin/restaurants", headers=auth_header(admin), params={"status": "nonsense"}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_STATUS"
