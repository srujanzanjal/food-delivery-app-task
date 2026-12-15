"""Shared setup for cart and order tests: a shop that is open, and a signed-in customer."""

from __future__ import annotations

import httpx

from app.modules.catalog.models import Restaurant
from tests.factories import add_menu, create_restaurant, create_user, create_zone
from tests.helpers import API, auth_header, login

DEVICE = {"X-Device-Id": "test-device-0001"}

ADDRESS = {
    "label": "Home",
    "line1": "12 Baner Road",
    "city": "Pune",
    "pincode": "411045",
    "latitude": 18.5598,
    "longitude": 73.7810,
}


async def open_shop(
    *,
    slug: str = "test-shop",
    name: str = "Test Shop",
    min_order_paise: int = 0,
    packaging_paise: int = 1500,
    dishes: list[tuple[str, int, bool]] | None = None,
) -> tuple[Restaurant, dict[str, object]]:
    """A live, open restaurant with one menu section. Returns it plus the first item."""
    owner = await create_user(phone=f"+91900000{abs(hash(slug)) % 10000:04d}")
    zone = await create_zone()
    restaurant = await create_restaurant(
        owner=owner, zone=zone, slug=slug, name=name, cuisines=["Test"]
    )
    restaurant.min_order_paise = min_order_paise
    restaurant.packaging_fee_paise = packaging_paise
    await restaurant.save()

    _, items = await add_menu(
        restaurant, section="Mains", dishes=dishes or [("Test Dish", 32000, True)]
    )
    first = {
        "menu_item_id": str(items[0].id),
        "name": items[0].name,
        "price_paise": items[0].price_paise,
        "restaurant": restaurant,
    }
    return restaurant, first


async def signed_in_customer(
    client: httpx.AsyncClient, phone: str = "9333333333"
) -> tuple[dict, str]:
    """Log in and save one address. Returns the tokens and the address id."""
    tokens = await login(client, phone)
    response = await client.post(f"{API}/me/addresses", headers=auth_header(tokens), json=ADDRESS)
    assert response.status_code == 201, response.text
    return tokens, response.json()["id"]


async def add_to_cart(
    client: httpx.AsyncClient,
    menu_item_id: str,
    *,
    quantity: int = 1,
    options: list[dict] | None = None,
    device: dict[str, str] | None = None,
    lat: float = 18.5598,
    lng: float = 73.7810,
) -> httpx.Response:
    return await client.post(
        f"{API}/cart/items",
        headers=device or DEVICE,
        params={"lat": lat, "lng": lng},
        json={"menu_item_id": menu_item_id, "quantity": quantity, "options": options or []},
    )
