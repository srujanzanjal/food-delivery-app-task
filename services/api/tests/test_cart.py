"""Cart behaviour: options, merging, one restaurant at a time, and the quote."""

from __future__ import annotations

import httpx

from tests.helpers import API
from tests.ordering_helpers import DEVICE, add_to_cart, open_shop


async def test_add_a_dish_and_price_it(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop()

    response = await add_to_cart(client, str(dish["menu_item_id"]))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["item_count"] == 1
    assert body["items"][0]["name"] == "Test Dish"
    assert body["items"][0]["quantity"] == 1
    assert body["items"][0]["line_total_paise"] == 32000

    breakdown = body["quote"]["breakdown"]
    assert breakdown["item_total_paise"] == 32000
    assert breakdown["packaging_paise"] == 1500
    assert breakdown["delivery_fee_paise"] == 2500
    assert breakdown["platform_fee_paise"] == 500
    assert breakdown["tax_paise"] == 2215
    assert breakdown["total_paise"] == 38715


async def test_adding_the_same_dish_merges_the_line(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop()
    await add_to_cart(client, str(dish["menu_item_id"]), quantity=2)
    response = await add_to_cart(client, str(dish["menu_item_id"]), quantity=1)

    body = response.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["quantity"] == 3
    assert body["items"][0]["line_total_paise"] == 96000
    assert body["item_count"] == 3


async def test_option_choices_change_the_price(client: httpx.AsyncClient) -> None:
    restaurant, _ = await open_shop(slug="biryani-shop")
    from tests.factories import add_menu

    _, items = await add_menu(restaurant, section="Biryani", dishes=[("Biryani", 40000, False)])
    biryani = next(item for item in items if item.name == "Biryani")
    # The factory attaches a Portion group to items named Biryani.

    response = await add_to_cart(
        client,
        str(biryani.id),
        options=[{"group": "Portion", "choice": "Half"}],
    )
    assert response.status_code == 201, response.text
    line = response.json()["items"][0]
    assert line["unit_price_paise"] == 35000
    assert line["options"][0]["choice"] == "Half"
    assert line["options"][0]["delta_paise"] == -5000


async def test_a_required_option_must_be_chosen(client: httpx.AsyncClient) -> None:
    restaurant, _ = await open_shop(slug="option-shop")
    from tests.factories import add_menu

    _, items = await add_menu(restaurant, section="Biryani", dishes=[("Biryani", 40000, False)])
    biryani = next(item for item in items if item.name == "Biryani")

    response = await add_to_cart(client, str(biryani.id))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "OPTIONS_REQUIRED"


async def test_an_unknown_choice_is_refused(client: httpx.AsyncClient) -> None:
    restaurant, _ = await open_shop(slug="bad-option-shop")
    from tests.factories import add_menu

    _, items = await add_menu(restaurant, section="Biryani", dishes=[("Biryani", 40000, False)])
    biryani = next(item for item in items if item.name == "Biryani")

    response = await add_to_cart(
        client, str(biryani.id), options=[{"group": "Portion", "choice": "Family"}]
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_OPTIONS"


async def test_a_second_restaurant_is_a_conflict(client: httpx.AsyncClient) -> None:
    _, first = await open_shop(slug="first-shop", name="First")
    _, second = await open_shop(slug="second-shop", name="Second")

    await add_to_cart(client, str(first["menu_item_id"]))
    response = await add_to_cart(client, str(second["menu_item_id"]))

    assert response.status_code == 409
    body = response.json()
    assert body["error"]["code"] == "CART_RESTAURANT_MISMATCH"
    assert body["error"]["details"]["cart_restaurant_id"]


async def test_sold_out_dish_cannot_be_added(client: httpx.AsyncClient) -> None:
    restaurant, dish = await open_shop(slug="soldout-shop")
    from app.db.ids import parse_object_id
    from app.modules.catalog.models import MenuItem

    item = await MenuItem.get(parse_object_id(str(dish["menu_item_id"])))
    assert item is not None
    item.available = False
    await item.save()

    response = await add_to_cart(client, str(dish["menu_item_id"]))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ITEM_UNAVAILABLE"


async def test_closed_kitchen_cannot_be_ordered_from(client: httpx.AsyncClient) -> None:
    restaurant, dish = await open_shop(slug="closed-shop")
    restaurant.is_open_override = False
    await restaurant.save()

    response = await add_to_cart(client, str(dish["menu_item_id"]))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "RESTAURANT_CLOSED"


async def test_quantity_limit_is_enforced(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="limit-shop")
    response = await add_to_cart(client, str(dish["menu_item_id"]), quantity=20)

    assert response.status_code == 201
    overflow = await add_to_cart(client, str(dish["menu_item_id"]), quantity=1)
    assert overflow.status_code == 422
    assert overflow.json()["error"]["code"] == "QUANTITY_LIMIT"


async def test_quantity_zero_removes_the_line(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="remove-shop")
    added = await add_to_cart(client, str(dish["menu_item_id"]), quantity=2)
    line_id = added.json()["items"][0]["line_id"]

    response = await client.patch(
        f"{API}/cart/items/{line_id}",
        headers=DEVICE,
        params={"lat": 18.5598, "lng": 73.7810},
        json={"quantity": 0},
    )
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["item_count"] == 0


async def test_clearing_the_cart(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="clear-shop")
    await add_to_cart(client, str(dish["menu_item_id"]))

    cleared = await client.delete(f"{API}/cart", headers=DEVICE)
    assert cleared.status_code == 200
    assert cleared.json()["cleared"] is True

    empty = await client.get(f"{API}/cart", headers=DEVICE)
    assert empty.status_code == 404
    assert empty.json()["error"]["code"] == "CART_NOT_FOUND"


async def test_cart_needs_a_device_id(client: httpx.AsyncClient) -> None:
    response = await client.get(f"{API}/cart")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "DEVICE_ID_REQUIRED"


async def test_carts_are_isolated_per_device(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="isolation-shop")
    await add_to_cart(client, str(dish["menu_item_id"]))

    other_device = {"X-Device-Id": "another-device-9999"}
    response = await client.get(f"{API}/cart", headers=other_device)
    assert response.status_code == 404
