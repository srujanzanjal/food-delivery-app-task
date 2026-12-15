"""The vendor path: apply, get approved, build a menu, go live, serve customers."""

from __future__ import annotations

import httpx

from app.db.ids import parse_object_id
from app.modules.users.models import User, UserRole
from tests.factories import INSIDE, add_menu, create_restaurant, create_user, create_zone
from tests.helpers import API, auth_header, login

APPLICATION = {
    "name": "Srujan's Kitchen",
    "cuisines": ["Maharashtrian", "Home Style"],
    "description": "Ghar ka khana, cooked in small batches",
    "line1": "7 Sahyadri Park",
    "city": "Pune",
    "pincode": "411045",
    "latitude": 18.5601,
    "longitude": 73.7812,
    "fssai_license": "1152299800123",
    "prep_time_min": 25,
    "min_order_paise": 19900,
}


async def admin_tokens(client: httpx.AsyncClient, phone: str = "9444444444") -> dict:
    tokens = await login(client, phone)
    user = await User.get(parse_object_id(tokens["user"]["id"]))
    assert user is not None
    user.roles = [UserRole.CUSTOMER, UserRole.ADMIN]
    await user.save()
    return tokens


async def test_application_grants_partner_role_and_blocks_the_menu(
    client: httpx.AsyncClient,
) -> None:
    tokens = await login(client, "9333333333")
    response = await client.post(
        f"{API}/partner/applications", headers=auth_header(tokens), json=APPLICATION
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "applied"
    assert body["can_manage_menu"] is False
    assert body["restaurant"]["slug"] == "srujans-kitchen"

    me = await client.get(f"{API}/me", headers=auth_header(tokens))
    assert "partner" in me.json()["roles"]

    blocked = await client.post(
        f"{API}/partner/menu/categories",
        headers=auth_header(tokens),
        json={"name": "Mains"},
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "RESTAURANT_NOT_APPROVED"


async def test_second_application_is_a_conflict(client: httpx.AsyncClient) -> None:
    tokens = await login(client, "9333333333")
    first = await client.post(
        f"{API}/partner/applications", headers=auth_header(tokens), json=APPLICATION
    )
    assert first.status_code == 201

    second = await client.post(
        f"{API}/partner/applications", headers=auth_header(tokens), json=APPLICATION
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "APPLICATION_EXISTS"


async def test_full_vendor_journey_reaches_the_feed(client: httpx.AsyncClient) -> None:
    tokens = await login(client, "9333333333")
    applied = await client.post(
        f"{API}/partner/applications", headers=auth_header(tokens), json=APPLICATION
    )
    restaurant_id = applied.json()["restaurant"]["id"]

    admin = await admin_tokens(client)
    zone = await create_zone()
    approved = await client.post(
        f"{API}/admin/restaurants/{restaurant_id}/approve",
        headers=auth_header(admin),
        json={"zone_id": str(zone.id), "commission_pct": 20},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"

    premature = await client.post(
        f"{API}/admin/restaurants/{restaurant_id}/publish", headers=auth_header(admin)
    )
    assert premature.status_code == 409
    assert premature.json()["error"]["code"] == "MENU_EMPTY"

    section = await client.post(
        f"{API}/partner/menu/categories",
        headers=auth_header(tokens),
        json={"name": "Thali", "sort_order": 0},
    )
    assert section.status_code == 201, section.text
    category_id = section.json()["id"]

    dish = await client.post(
        f"{API}/partner/menu/items",
        headers=auth_header(tokens),
        json={
            "category_id": category_id,
            "name": "Kolhapuri Thali",
            "description": "Three bowls, two rotis, rice",
            "price_paise": 34000,
            "veg": True,
        },
    )
    assert dish.status_code == 201, dish.text
    assert dish.json()["price_paise"] == 34000

    published = await client.post(
        f"{API}/admin/restaurants/{restaurant_id}/publish", headers=auth_header(admin)
    )
    assert published.status_code == 200
    assert published.json()["status"] == "live"

    feed = await client.get(f"{API}/restaurants", params={"lat": INSIDE[0], "lng": INSIDE[1]})
    slugs = [card["slug"] for card in feed.json()["restaurants"]]
    assert "srujans-kitchen" in slugs

    page = await client.get(f"{API}/restaurants/srujans-kitchen")
    assert page.status_code == 200
    assert page.json()["categories"][0]["items"][0]["name"] == "Kolhapuri Thali"


async def test_available_now_switch_closes_the_kitchen_for_customers(
    client: httpx.AsyncClient,
) -> None:
    tokens = await login(client, "9333333333")
    applied = await client.post(
        f"{API}/partner/applications", headers=auth_header(tokens), json=APPLICATION
    )
    restaurant_id = applied.json()["restaurant"]["id"]

    closed = await client.patch(
        f"{API}/partner/availability",
        headers=auth_header(tokens),
        json={"is_open_override": False},
    )
    assert closed.status_code == 200
    assert closed.json()["restaurant"]["is_open"] is False

    reopened = await client.patch(
        f"{API}/partner/availability",
        headers=auth_header(tokens),
        json={"is_open_override": True},
    )
    assert reopened.json()["restaurant"]["is_open"] is True
    assert restaurant_id


async def test_partner_cannot_touch_another_restaurant(client: httpx.AsyncClient) -> None:
    intruder = await login(client, "9333333333")
    await client.post(
        f"{API}/partner/applications", headers=auth_header(intruder), json=APPLICATION
    )

    owner = await create_user(phone="9555555555")
    zone = await create_zone()
    "other menu"
    from app.modules.catalog.models import RestaurantStatus

    victim = await create_restaurant(
        owner=owner,
        zone=zone,
        status=RestaurantStatus.LIVE,
        name="Someone Else",
        slug="someone-else",
    )
    _, items = await add_menu(victim)

    response = await client.patch(
        f"{API}/partner/menu/items/{items[0].id}",
        headers=auth_header(intruder),
        json={"price_paise": 100},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


async def test_invalid_option_group_is_refused(client: httpx.AsyncClient) -> None:
    tokens = await login(client, "9333333333")
    applied = await client.post(
        f"{API}/partner/applications", headers=auth_header(tokens), json=APPLICATION
    )
    restaurant_id = applied.json()["restaurant"]["id"]

    admin = await admin_tokens(client)
    await client.post(
        f"{API}/admin/restaurants/{restaurant_id}/approve",
        headers=auth_header(admin),
        json={},
    )
    section = await client.post(
        f"{API}/partner/menu/categories", headers=auth_header(tokens), json={"name": "Mains"}
    )
    category_id = section.json()["id"]

    bad = await client.post(
        f"{API}/partner/menu/items",
        headers=auth_header(tokens),
        json={
            "category_id": category_id,
            "name": "Broken Options",
            "price_paise": 25000,
            "option_groups": [{"name": "Size", "min_select": 1, "max_select": 1, "choices": []}],
        },
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "INVALID_OPTIONS"


async def test_deleting_a_category_with_items_is_refused(client: httpx.AsyncClient) -> None:
    tokens = await login(client, "9333333333")
    applied = await client.post(
        f"{API}/partner/applications", headers=auth_header(tokens), json=APPLICATION
    )
    admin = await admin_tokens(client)
    await client.post(
        f"{API}/admin/restaurants/{applied.json()['restaurant']['id']}/approve",
        headers=auth_header(admin),
        json={},
    )

    section = await client.post(
        f"{API}/partner/menu/categories", headers=auth_header(tokens), json={"name": "Mains"}
    )
    category_id = section.json()["id"]
    await client.post(
        f"{API}/partner/menu/items",
        headers=auth_header(tokens),
        json={"category_id": category_id, "name": "Thali", "price_paise": 30000},
    )

    response = await client.delete(
        f"{API}/partner/menu/categories/{category_id}", headers=auth_header(tokens)
    )
    assert response.status_code == 409
    assert response.json()["error"]["details"]["item_count"] == 1
