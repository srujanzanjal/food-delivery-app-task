"""Saved addresses: the customer's delivery points."""

from __future__ import annotations

import httpx

from tests.helpers import API, auth_header, login


def _address_payload(**overrides: object) -> dict:
    payload = {
        "label": "Home",
        "line1": "12 Baner Road",
        "city": "Pune",
        "pincode": "411045",
        "latitude": 18.5596,
        "longitude": 73.7808,
        "instructions": "Blue gate, ring twice",
    }
    payload.update(overrides)
    return payload


async def test_create_and_list_addresses(client: httpx.AsyncClient) -> None:
    tokens = await login(client)
    headers = auth_header(tokens)

    created = await client.post(f"{API}/me/addresses", headers=headers, json=_address_payload())
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["label"] == "Home"
    assert body["latitude"] == 18.5596
    assert body["longitude"] == 73.7808

    listed = await client.get(f"{API}/me/addresses", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == body["id"]


async def test_first_address_becomes_the_default(client: httpx.AsyncClient) -> None:
    from app.db.ids import parse_object_id
    from app.modules.users.models import User

    tokens = await login(client)
    headers = auth_header(tokens)
    created = await client.post(f"{API}/me/addresses", headers=headers, json=_address_payload())
    address_id = created.json()["id"]

    user = await User.get(parse_object_id(tokens["user"]["id"]))
    assert user is not None
    assert user.default_address_id == address_id


async def test_delete_address(client: httpx.AsyncClient) -> None:
    tokens = await login(client)
    headers = auth_header(tokens)
    created = await client.post(f"{API}/me/addresses", headers=headers, json=_address_payload())
    address_id = created.json()["id"]

    deleted = await client.delete(f"{API}/me/addresses/{address_id}", headers=headers)
    assert deleted.status_code == 204

    listed = await client.get(f"{API}/me/addresses", headers=headers)
    assert listed.json() == []


async def test_cannot_delete_another_users_address(client: httpx.AsyncClient) -> None:
    owner = await login(client, phone="9111111111")
    other = await login(client, phone="9222222222")

    created = await client.post(
        f"{API}/me/addresses", headers=auth_header(owner), json=_address_payload()
    )
    address_id = created.json()["id"]

    response = await client.delete(f"{API}/me/addresses/{address_id}", headers=auth_header(other))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


async def test_malformed_address_id_is_not_a_server_error(client: httpx.AsyncClient) -> None:
    tokens = await login(client)
    response = await client.delete(f"{API}/me/addresses/not-an-id", headers=auth_header(tokens))
    assert response.status_code == 404


async def test_latitude_outside_range_is_rejected(client: httpx.AsyncClient) -> None:
    tokens = await login(client)
    response = await client.post(
        f"{API}/me/addresses",
        headers=auth_header(tokens),
        json=_address_payload(latitude=181),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
