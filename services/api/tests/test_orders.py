"""Placing a cash-on-delivery order: snapshot, guards, idempotency, cancellation."""

from __future__ import annotations

import httpx

from tests.helpers import API, auth_header
from tests.ordering_helpers import DEVICE, add_to_cart, open_shop, signed_in_customer


async def test_place_a_cod_order(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="order-shop")
    tokens, address_id = await signed_in_customer(client)
    quote = (await add_to_cart(client, str(dish["menu_item_id"]))).json()["quote"]["breakdown"]

    response = await client.post(
        f"{API}/orders",
        headers={**DEVICE, **auth_header(tokens)},
        json={"address_id": address_id, "payment_method": "cod"},
    )
    assert response.status_code == 201, response.text
    order = response.json()

    assert order["order_number"].startswith("FD-")
    assert order["status"] == "placed"
    assert order["payment_method"] == "cod"
    assert order["payment_status"] == "pending"
    assert order["pricing"]["total_paise"] == quote["total_paise"]
    assert order["items"][0]["name"] == "Test Dish"
    assert order["address"]["line1"] == "12 Baner Road"
    assert order["eta_minutes"] >= 5
    assert order["timeline"][0]["event"] == "placed"

    # The cart is consumed by the order.
    cart = await client.get(f"{API}/cart", headers=DEVICE)
    assert cart.status_code == 404


async def test_an_empty_cart_cannot_be_ordered(client: httpx.AsyncClient) -> None:
    await open_shop(slug="empty-cart-shop")
    tokens, address_id = await signed_in_customer(client)

    response = await client.post(
        f"{API}/orders",
        headers={**DEVICE, **auth_header(tokens)},
        json={"address_id": address_id},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CART_NOT_FOUND"


async def test_login_is_required_to_order(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="no-auth-shop")
    await add_to_cart(client, str(dish["menu_item_id"]))

    response = await client.post(
        f"{API}/orders", headers=DEVICE, json={"address_id": "665f00000000000000000000"}
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"


async def test_minimum_order_is_enforced(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="min-order-shop", min_order_paise=50000)
    tokens, address_id = await signed_in_customer(client, phone="9333333344")
    await add_to_cart(client, str(dish["menu_item_id"]))

    response = await client.post(
        f"{API}/orders",
        headers={**DEVICE, **auth_header(tokens)},
        json={"address_id": address_id},
    )
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "MIN_ORDER_NOT_MET"
    assert body["error"]["details"]["shortfall_paise"] == 18000


async def test_cash_on_delivery_has_a_ceiling(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="cod-ceiling-shop", dishes=[("Expensive Platter", 600000, True)])
    tokens, address_id = await signed_in_customer(client, phone="9333333355")
    await add_to_cart(client, str(dish["menu_item_id"]))

    response = await client.post(
        f"{API}/orders",
        headers={**DEVICE, **auth_header(tokens)},
        json={"address_id": address_id},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "COD_LIMIT_EXCEEDED"


async def test_someone_elses_address_is_refused(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="address-shop")
    tokens, _ = await signed_in_customer(client, phone="9333333366")
    _, other_address = await signed_in_customer(client, phone="9333333377")
    await add_to_cart(client, str(dish["menu_item_id"]))

    response = await client.post(
        f"{API}/orders",
        headers={**DEVICE, **auth_header(tokens)},
        json={"address_id": other_address},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


async def test_idempotency_key_returns_the_same_order(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="idem-shop")
    tokens, address_id = await signed_in_customer(client, phone="9333333388")
    await add_to_cart(client, str(dish["menu_item_id"]))

    headers = {**DEVICE, **auth_header(tokens), "Idempotency-Key": "order-once-1"}
    first = await client.post(f"{API}/orders", headers=headers, json={"address_id": address_id})
    assert first.status_code == 201

    second = await client.post(f"{API}/orders", headers=headers, json={"address_id": address_id})
    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["order_number"] == first.json()["order_number"]

    listed = await client.get(f"{API}/orders", headers=auth_header(tokens))
    assert listed.json()["count"] == 1


async def test_order_history_and_detail(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="history-shop")
    tokens, address_id = await signed_in_customer(client, phone="9333333399")
    await add_to_cart(client, str(dish["menu_item_id"]))
    placed = await client.post(
        f"{API}/orders",
        headers={**DEVICE, **auth_header(tokens)},
        json={"address_id": address_id},
    )
    order_id = placed.json()["id"]

    listed = await client.get(f"{API}/orders", headers=auth_header(tokens))
    assert listed.status_code == 200
    assert listed.json()["count"] == 1
    assert listed.json()["orders"][0]["id"] == order_id

    detail = await client.get(f"{API}/orders/{order_id}", headers=auth_header(tokens))
    assert detail.status_code == 200
    assert detail.json()["order_number"] == placed.json()["order_number"]

    stranger = await signed_in_customer(client, phone="9333333311")
    stranger_tokens, _ = stranger
    forbidden = await client.get(f"{API}/orders/{order_id}", headers=auth_header(stranger_tokens))
    assert forbidden.status_code == 404


async def test_cancelling_an_order(client: httpx.AsyncClient) -> None:
    _, dish = await open_shop(slug="cancel-shop")
    tokens, address_id = await signed_in_customer(client, phone="9333333322")
    await add_to_cart(client, str(dish["menu_item_id"]))
    placed = await client.post(
        f"{API}/orders",
        headers={**DEVICE, **auth_header(tokens)},
        json={"address_id": address_id},
    )
    order_id = placed.json()["id"]

    cancelled = await client.post(
        f"{API}/orders/{order_id}/cancel",
        headers=auth_header(tokens),
        json={"reason": "Changed my mind"},
    )
    assert cancelled.status_code == 200
    body = cancelled.json()
    assert body["status"] == "cancelled"
    assert body["cancel_reason"] == "Changed my mind"
    assert body["timeline"][-1]["event"] == "cancelled"

    again = await client.post(
        f"{API}/orders/{order_id}/cancel", headers=auth_header(tokens), json={}
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "INVALID_TRANSITION"
