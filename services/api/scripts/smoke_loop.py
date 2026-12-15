"""End-to-end smoke test against a running dev API.

    python -m scripts.smoke_loop

Drives the whole COD loop with real HTTP calls: browse a menu, add to cart,
order, restaurant accepts, rider claims, picks up, delivers with the door OTP.
Needs the API running with APP_ENV=local (OTP echo on) and the seed applied.
"""

from __future__ import annotations

import sys

import httpx

BASE = "http://127.0.0.1:8000/api/v1"
DEVICE = {"X-Device-Id": "smoke-device-0001"}
LAT, LNG = 18.5598, 73.7810


def login(client: httpx.Client, phone: str) -> dict[str, str]:
    code = client.post(f"{BASE}/auth/otp/request", json={"phone": phone}).json()["dev_code"]
    body = client.post(f"{BASE}/auth/otp/verify", json={"phone": phone, "code": code}).json()
    return {"Authorization": f"Bearer {body['access_token']}"}


def step(name: str, detail: str = "") -> None:
    print(f"  {name:<34}{detail}")


def main() -> int:
    client = httpx.Client(timeout=20)
    try:
        feed = client.get(f"{BASE}/restaurants", params={"lat": LAT, "lng": LNG}).json()
        shop = next(r for r in feed["restaurants"] if r["slug"] == "konkani-spice")
        menu = client.get(
            f"{BASE}/restaurants/konkani-spice", params={"lat": LAT, "lng": LNG}
        ).json()
        dish = menu["categories"][0]["items"][0]
        step("menu loaded", f"{shop['name']} · {dish['name']} ₹{dish['price_paise'] / 100:.0f}")

        customer = login(client, "9876543210")
        address = client.post(
            f"{BASE}/me/addresses",
            headers=customer,
            json={
                "label": "Home",
                "line1": "12 Baner Road",
                "city": "Pune",
                "pincode": "411045",
                "latitude": LAT,
                "longitude": LNG,
            },
        ).json()

        cart = client.post(
            f"{BASE}/cart/items",
            headers={**DEVICE},
            params={"lat": LAT, "lng": LNG},
            json={"menu_item_id": dish["id"], "quantity": 1, "options": []},
        )
        if cart.status_code == 409:
            client.delete(f"{BASE}/cart", headers=DEVICE)
            cart = client.post(
                f"{BASE}/cart/items",
                headers={**DEVICE},
                params={"lat": LAT, "lng": LNG},
                json={"menu_item_id": dish["id"], "quantity": 1, "options": []},
            )
        cart.raise_for_status()
        total = cart.json()["quote"]["breakdown"]["total_paise"]
        step("cart priced", f"₹{total / 100:.2f}")

        placed = client.post(
            f"{BASE}/orders",
            headers={**DEVICE, **customer},
            json={"address_id": address["id"]},
        )
        placed.raise_for_status()
        order = placed.json()
        step("order placed", f"{order['order_number']} · {order['status']}")

        partner = login(client, "+919000000002")
        accepted = client.post(
            f"{BASE}/partner/orders/{order['id']}/accept",
            headers=partner,
            json={"prep_time_min": 15},
        )
        accepted.raise_for_status()
        step("restaurant accepted", accepted.json()["status"])

        rider = login(client, "+919000000030")
        online = client.post(
            f"{BASE}/rider/availability",
            headers=rider,
            json={"online": True, "latitude": LAT, "longitude": LNG},
        )
        online.raise_for_status()

        offers = client.get(f"{BASE}/rider/offers", headers=rider).json()["offers"]
        offer = next(o for o in offers if o["order_id"] == order["id"])
        step("rider sees offer", f"collect ₹{offer['collect_paise'] / 100:.0f}")

        claimed = client.post(f"{BASE}/rider/offers/{offer['delivery_id']}/accept", headers=rider)
        claimed.raise_for_status()
        step("rider claimed", claimed.json()["delivery_status"])

        ready = client.post(f"{BASE}/partner/orders/{order['id']}/ready", headers=partner)
        ready.raise_for_status()
        step("restaurant packed", ready.json()["status"])

        for status in ("at_store", "picked_up", "reached_customer"):
            step_response = client.post(
                f"{BASE}/rider/deliveries/{offer['delivery_id']}/status",
                headers=rider,
                json={"status": status},
            )
            step_response.raise_for_status()
            step(f"rider {status}", step_response.json()["order_status"])

        detail = client.get(f"{BASE}/orders/{order['id']}", headers=customer).json()
        otp = detail["delivery_otp"]
        assert otp, "door OTP should be visible once dispatched"

        done = client.post(
            f"{BASE}/rider/deliveries/{offer['delivery_id']}/complete",
            headers=rider,
            json={"otp": otp},
        )
        done.raise_for_status()
        step("delivered with OTP", done.json()["order_status"])

        final = client.get(f"{BASE}/orders/{order['id']}", headers=customer).json()
        earnings = client.get(f"{BASE}/rider/earnings", headers=rider).json()
        print(
            f"\nORDER {final['order_number']}: {final['status']} · "
            f"{final['payment_status']} · ₹{final['pricing']['total_paise'] / 100:.2f}"
        )
        print(f"TIMELINE: {' -> '.join(entry['event'] for entry in final['timeline'])}")
        print(
            f"RIDER: {earnings['deliveries_completed']} delivered · "
            f"₹{earnings['cash_in_hand_paise'] / 100:.2f} cash in hand"
        )

        # Leave the rider offline again so repeated runs start clean.
        client.post(f"{BASE}/rider/availability", headers=rider, json={"online": False})
        return 0 if final["status"] == "delivered" else 1
    except Exception as exc:  # noqa: BLE001 - a smoke script should explain itself
        print(f"SMOKE FAILED: {type(exc).__name__}: {exc}")
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
