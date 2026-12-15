"""The fulfilment loop: restaurant accepts, rider delivers, OTP closes it."""

from __future__ import annotations

import httpx

from app.modules.users.models import UserRole
from tests.factories import add_menu, create_restaurant, create_user, create_zone
from tests.helpers import API, auth_header, login
from tests.ordering_helpers import DEVICE, add_to_cart, signed_in_customer
from tests.test_partner_flow import admin_tokens

PARTNER_PHONE = "9000000201"


async def open_kitchen(slug: str = "live-kitchen"):  # noqa: ANN201 - (restaurant, dish, owner)
    owner = await create_user(
        phone=f"+91{PARTNER_PHONE}", roles=[UserRole.PARTNER, UserRole.CUSTOMER]
    )
    zone = await create_zone()
    restaurant = await create_restaurant(
        owner=owner, zone=zone, slug=slug, name="Live Kitchen", cuisines=["Test"]
    )
    restaurant.min_order_paise = 0
    await restaurant.save()
    _, items = await add_menu(restaurant, dishes=[("Dish", 30000, True)])
    return restaurant, items[0], owner


async def place_test_order(client: httpx.AsyncClient) -> tuple[str, dict, dict]:
    """Returns (order_id, customer tokens, placed body) for a fresh order."""
    _, dish, _ = await open_kitchen()
    customer, address_id = await signed_in_customer(client, phone="9333333555")
    await add_to_cart(client, str(dish.id))
    placed = await client.post(
        f"{API}/orders",
        headers={**DEVICE, **auth_header(customer)},
        json={"address_id": address_id},
    )
    assert placed.status_code == 201, placed.text
    return placed.json()["id"], customer, placed.json()


async def register_and_online_rider(
    client: httpx.AsyncClient, phone: str = "9666666666", name: str = "Ravi"
) -> dict:
    admin = await admin_tokens(client, "9444444444")
    created = await client.post(
        f"{API}/admin/riders",
        headers=auth_header(admin),
        json={"phone": phone, "name": name},
    )
    assert created.status_code == 201, created.text

    rider = await login(client, phone)
    online = await client.post(
        f"{API}/rider/availability",
        headers=auth_header(rider),
        json={"online": True, "latitude": 18.5599, "longitude": 73.7811},
    )
    assert online.status_code == 200, online.text
    return rider


async def test_restaurant_accepts_and_rider_delivers(client: httpx.AsyncClient) -> None:
    order_id, customer, _ = await place_test_order(client)
    partner = await login(client, PARTNER_PHONE)

    accepted = await client.post(
        f"{API}/partner/orders/{order_id}/accept",
        headers=auth_header(partner),
        json={"prep_time_min": 15},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "accepted"
    assert [entry["event"] for entry in accepted.json()["timeline"]] == ["placed", "accepted"]

    rider = await register_and_online_rider(client)

    offers = await client.get(f"{API}/rider/offers", headers=auth_header(rider))
    assert offers.status_code == 200
    body = offers.json()
    assert len(body["offers"]) == 1
    offer = body["offers"][0]
    assert offer["order_number"].startswith("FD-")
    assert offer["collect_paise"] > 0
    delivery_id = offer["delivery_id"]

    claimed = await client.post(
        f"{API}/rider/offers/{delivery_id}/accept", headers=auth_header(rider)
    )
    assert claimed.status_code == 200
    assert claimed.json()["delivery_status"] == "assigned"

    ready = await client.post(
        f"{API}/partner/orders/{order_id}/ready", headers=auth_header(partner)
    )
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"

    for status in ("at_store", "picked_up", "reached_customer"):
        step = await client.post(
            f"{API}/rider/deliveries/{delivery_id}/status",
            headers=auth_header(rider),
            json={"status": status},
        )
        assert step.status_code == 200, step.text

    dispatched = await client.get(f"{API}/orders/{order_id}", headers=auth_header(customer))
    assert dispatched.json()["status"] == "dispatched"
    otp = dispatched.json()["delivery_otp"]
    assert otp and len(otp) == 4

    completed = await client.post(
        f"{API}/rider/deliveries/{delivery_id}/complete",
        headers=auth_header(rider),
        json={"otp": otp},
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["order_status"] == "delivered"

    final = await client.get(f"{API}/orders/{order_id}", headers=auth_header(customer))
    body = final.json()
    assert body["status"] == "delivered"
    assert body["payment_status"] == "captured"
    assert body["delivery_otp"] is None
    assert [entry["event"] for entry in body["timeline"]] == [
        "placed",
        "accepted",
        "rider_assigned",
        "ready",
        "dispatched",
        "delivered",
    ]

    earnings = await client.get(f"{API}/rider/earnings", headers=auth_header(rider))
    assert earnings.json()["deliveries_completed"] == 1
    assert earnings.json()["cash_in_hand_paise"] == body["pricing"]["total_paise"]


async def test_restaurant_rejects_with_a_reason(client: httpx.AsyncClient) -> None:
    order_id, customer, _ = await place_test_order(client)
    partner = await login(client, PARTNER_PHONE)

    rejected = await client.post(
        f"{API}/partner/orders/{order_id}/reject",
        headers=auth_header(partner),
        json={"reason": "Out of paneer"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["reject_reason"] == "Out of paneer"

    customer_view = await client.get(f"{API}/orders/{order_id}", headers=auth_header(customer))
    assert customer_view.json()["status"] == "rejected"


async def test_cannot_accept_a_foreign_order(client: httpx.AsyncClient) -> None:
    order_id, _, _ = await place_test_order(client)

    other_owner = await create_user(
        phone="+919000000299", roles=[UserRole.PARTNER, UserRole.CUSTOMER]
    )
    zone = await create_zone()
    await create_restaurant(owner=other_owner, zone=zone, slug="other-kitchen", name="Other")
    intruder = await login(client, "9000000299")

    response = await client.post(
        f"{API}/partner/orders/{order_id}/accept", headers=auth_header(intruder), json={}
    )
    assert response.status_code == 404


async def test_two_riders_cannot_take_the_same_delivery(client: httpx.AsyncClient) -> None:
    order_id, _, _ = await place_test_order(client)
    partner = await login(client, PARTNER_PHONE)
    await client.post(
        f"{API}/partner/orders/{order_id}/accept", headers=auth_header(partner), json={}
    )

    first = await register_and_online_rider(client, phone="9666666666", name="First")
    second = await register_and_online_rider(client, phone="9777777777", name="Second")

    first_offers = await client.get(f"{API}/rider/offers", headers=auth_header(first))
    delivery_id = first_offers.json()["offers"][0]["delivery_id"]

    # The second rider is told about the same job only while it is unassigned.
    second_offers = await client.get(f"{API}/rider/offers", headers=auth_header(second))
    assert delivery_id in [offer["delivery_id"] for offer in second_offers.json()["offers"]]

    win = await client.post(f"{API}/rider/offers/{delivery_id}/accept", headers=auth_header(first))
    assert win.status_code == 200

    loss = await client.post(
        f"{API}/rider/offers/{delivery_id}/accept", headers=auth_header(second)
    )
    assert loss.status_code == 409
    assert loss.json()["error"]["code"] in {"DELIVERY_TAKEN", "OFFER_EXPIRED"}


async def test_a_wrong_door_code_is_refused(client: httpx.AsyncClient) -> None:
    order_id, customer, _ = await place_test_order(client)
    partner = await login(client, PARTNER_PHONE)
    await client.post(
        f"{API}/partner/orders/{order_id}/accept", headers=auth_header(partner), json={}
    )
    rider = await register_and_online_rider(client)
    offers = await client.get(f"{API}/rider/offers", headers=auth_header(rider))
    delivery_id = offers.json()["offers"][0]["delivery_id"]
    await client.post(f"{API}/rider/offers/{delivery_id}/accept", headers=auth_header(rider))

    await client.post(f"{API}/partner/orders/{order_id}/ready", headers=auth_header(partner))

    for status in ("at_store", "picked_up"):
        await client.post(
            f"{API}/rider/deliveries/{delivery_id}/status",
            headers=auth_header(rider),
            json={"status": status},
        )

    order = await client.get(f"{API}/orders/{order_id}", headers=auth_header(customer))
    otp = order.json()["delivery_otp"]
    wrong = "0000" if otp != "0000" else "1111"

    response = await client.post(
        f"{API}/rider/deliveries/{delivery_id}/complete",
        headers=auth_header(rider),
        json={"otp": wrong},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "DELIVERY_OTP_INVALID"

    still = await client.get(f"{API}/orders/{order_id}", headers=auth_header(customer))
    assert still.json()["status"] == "dispatched"


async def test_customer_cannot_use_rider_routes(client: httpx.AsyncClient) -> None:
    customer = await login(client, "9333333999")
    response = await client.get(f"{API}/rider/offers", headers=auth_header(customer))
    assert response.status_code == 403


async def test_offline_rider_sees_no_offers(client: httpx.AsyncClient) -> None:
    order_id, _, _ = await place_test_order(client)
    partner = await login(client, PARTNER_PHONE)
    await client.post(
        f"{API}/partner/orders/{order_id}/accept", headers=auth_header(partner), json={}
    )

    admin = await admin_tokens(client, "9444444444")
    await client.post(
        f"{API}/admin/riders",
        headers=auth_header(admin),
        json={"phone": "9666666666", "name": "Offline Rider"},
    )
    rider = await login(client, "9666666666")

    offers = await client.get(f"{API}/rider/offers", headers=auth_header(rider))
    assert offers.status_code == 200
    assert offers.json()["offers"] == []
