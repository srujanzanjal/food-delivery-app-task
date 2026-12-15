"""Public catalogue: serviceability, feed, restaurant page, search."""

from __future__ import annotations

import httpx

from tests.factories import (
    INSIDE,
    OUTSIDE,
    add_menu,
    create_restaurant,
    create_user,
    create_zone,
)
from tests.helpers import API


async def test_serviceable_point_reports_zone_and_count(client: httpx.AsyncClient) -> None:
    owner = await create_user()
    zone = await create_zone()
    await create_restaurant(owner=owner, zone=zone)

    response = await client.get(
        f"{API}/serviceability/check", params={"lat": INSIDE[0], "lng": INSIDE[1]}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["serviceable"] is True
    assert body["zone"]["name"] == "Baner"
    assert body["zone"]["city"] == "Pune"
    assert body["restaurant_count"] == 1
    assert body["delivery_fee_paise"] % 100 == 0


async def test_point_outside_every_zone_is_refused(client: httpx.AsyncClient) -> None:
    await create_zone()
    response = await client.get(
        f"{API}/serviceability/check", params={"lat": OUTSIDE[0], "lng": OUTSIDE[1]}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["serviceable"] is False
    assert body["zone"] is None
    assert "do not deliver" in body["message"]


async def test_zone_list_feeds_the_location_picker(client: httpx.AsyncClient) -> None:
    await create_zone(name="Baner")
    await create_zone(name="Kothrud", center=(18.5074, 73.8077))

    response = await client.get(f"{API}/serviceability/zones")
    assert response.status_code == 200
    names = {zone["name"] for zone in response.json()}
    assert names == {"Baner", "Kothrud"}


async def test_feed_lists_live_restaurants_nearest_first(client: httpx.AsyncClient) -> None:
    owner = await create_user()
    zone = await create_zone()
    await create_restaurant(
        owner=owner, zone=zone, name="Near Kitchen", slug="near-kitchen", latitude=18.5598
    )
    far_owner = await create_user(phone="+919876500001")
    await create_restaurant(
        owner=far_owner, zone=zone, name="Far Kitchen", slug="far-kitchen", latitude=18.5950
    )

    response = await client.get(f"{API}/restaurants", params={"lat": INSIDE[0], "lng": INSIDE[1]})
    assert response.status_code == 200
    body = response.json()
    assert body["serviceable"] is True
    assert body["count"] == 2
    slugs = [card["slug"] for card in body["restaurants"]]
    assert slugs == ["near-kitchen", "far-kitchen"]

    nearest = body["restaurants"][0]
    assert nearest["distance_km"] is not None
    assert nearest["eta_min"] >= nearest["prep_time_min"]
    assert nearest["delivery_fee_paise"] is not None


async def test_feed_keeps_pending_vendors_out(client: httpx.AsyncClient) -> None:
    from app.modules.catalog.models import RestaurantStatus

    owner = await create_user()
    zone = await create_zone()
    await create_restaurant(
        owner=owner,
        zone=zone,
        name="Not Yet",
        slug="not-yet",
        status=RestaurantStatus.APPROVED,
    )

    body = (
        await client.get(f"{API}/restaurants", params={"lat": INSIDE[0], "lng": INSIDE[1]})
    ).json()
    assert body["count"] == 0


async def test_closed_kitchen_sorts_last_but_stays_visible(client: httpx.AsyncClient) -> None:
    owner = await create_user()
    zone = await create_zone()
    await create_restaurant(
        owner=owner,
        zone=zone,
        name="Shut",
        slug="shut",
        latitude=18.5597,
        is_open_override=False,
    )
    open_owner = await create_user(phone="+919876500002")
    await create_restaurant(
        owner=open_owner,
        zone=zone,
        name="Open",
        slug="open",
        latitude=18.5599,
        is_open_override=True,
    )

    body = (
        await client.get(f"{API}/restaurants", params={"lat": INSIDE[0], "lng": INSIDE[1]})
    ).json()
    assert [card["slug"] for card in body["restaurants"]] == ["open", "shut"]
    assert body["restaurants"][1]["is_open"] is False


async def test_feed_filters(client: httpx.AsyncClient) -> None:
    owner = await create_user()
    zone = await create_zone()
    await create_restaurant(
        owner=owner,
        zone=zone,
        name="Veg Only",
        slug="veg-only",
        veg_only=True,
        cuisines=["Pure Veg"],
        rating=4.6,
    )
    other = await create_user(phone="+919876500003")
    await create_restaurant(
        owner=other,
        zone=zone,
        name="Mixed",
        slug="mixed",
        cuisines=["North Indian"],
        rating=3.4,
    )

    veg = (
        await client.get(
            f"{API}/restaurants",
            params={"lat": INSIDE[0], "lng": INSIDE[1], "veg": True},
        )
    ).json()
    assert [card["slug"] for card in veg["restaurants"]] == ["veg-only"]
    assert veg["count"] == 1
    assert veg["total_count"] == 2

    cuisine = (
        await client.get(
            f"{API}/restaurants",
            params={"lat": INSIDE[0], "lng": INSIDE[1], "cuisine": "north indian"},
        )
    ).json()
    assert [card["slug"] for card in cuisine["restaurants"]] == ["mixed"]

    rated = (
        await client.get(
            f"{API}/restaurants",
            params={"lat": INSIDE[0], "lng": INSIDE[1], "min_rating": 4.0},
        )
    ).json()
    assert [card["slug"] for card in rated["restaurants"]] == ["veg-only"]

    by_rating = (
        await client.get(
            f"{API}/restaurants",
            params={"lat": INSIDE[0], "lng": INSIDE[1], "sort": "rating"},
        )
    ).json()
    assert [card["slug"] for card in by_rating["restaurants"]] == ["veg-only", "mixed"]


async def test_restaurant_page_groups_the_menu(client: httpx.AsyncClient) -> None:
    owner = await create_user()
    zone = await create_zone()
    restaurant = await create_restaurant(
        owner=owner, zone=zone, name="Biryani Place", slug="biryani-place"
    )
    await add_menu(restaurant, section="Biryani", dishes=[("Biryani", 38000, False)])
    await add_menu(restaurant, section="Sides", dishes=[("Raita", 8000, True)])

    response = await client.get(
        f"{API}/restaurants/biryani-place",
        params={"lat": INSIDE[0], "lng": INSIDE[1]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["restaurant"]["slug"] == "biryani-place"
    assert body["restaurant"]["eta_min"] is not None
    assert [section["name"] for section in body["categories"]] == ["Biryani", "Sides"]

    biryani = body["categories"][0]["items"][0]
    assert biryani["price_paise"] == 38000
    assert biryani["option_groups"][0]["name"] == "Portion"
    assert len(biryani["option_groups"][0]["choices"]) == 2
    assert body["item_count"] == 2


async def test_unknown_restaurant_is_404(client: httpx.AsyncClient) -> None:
    response = await client.get(f"{API}/restaurants/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


async def test_search_finds_dishes_and_restaurants(client: httpx.AsyncClient) -> None:
    owner = await create_user()
    zone = await create_zone()
    restaurant = await create_restaurant(
        owner=owner, zone=zone, name="Konkani Spice", slug="konkani-spice", cuisines=["Coastal"]
    )
    await add_menu(restaurant, dishes=[("Koliwada Prawns", 34000, False)])

    response = await client.get(
        f"{API}/search", params={"q": "Koliwada", "lat": INSIDE[0], "lng": INSIDE[1]}
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["dishes"]) == 1
    assert body["dishes"][0]["restaurant_slug"] == "konkani-spice"
    assert body["dishes"][0]["name"] == "Koliwada Prawns"

    by_name = await client.get(
        f"{API}/search", params={"q": "Konkani", "lat": INSIDE[0], "lng": INSIDE[1]}
    )
    assert [r["slug"] for r in by_name.json()["restaurants"]] == ["konkani-spice"]


async def test_one_character_search_is_refused(client: httpx.AsyncClient) -> None:
    response = await client.get(
        f"{API}/search", params={"q": "k", "lat": INSIDE[0], "lng": INSIDE[1]}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "SEARCH_TOO_SHORT"


async def test_cuisine_rail_counts_live_restaurants(client: httpx.AsyncClient) -> None:
    owner = await create_user()
    zone = await create_zone()
    await create_restaurant(owner=owner, zone=zone, slug="a", cuisines=["Biryani", "Kebabs"])
    other = await create_user(phone="+919876500004")
    await create_restaurant(owner=other, zone=zone, slug="b", cuisines=["Biryani"])

    response = await client.get(f"{API}/cuisines")
    assert response.status_code == 200
    counts = {row["name"]: row["restaurant_count"] for row in response.json()}
    assert counts["Biryani"] == 2
    assert counts["Kebabs"] == 1
