"""Small helpers shared by the test modules."""

from __future__ import annotations

import httpx

API = "/api/v1"


async def request_code(client: httpx.AsyncClient, phone: str = "9876543210") -> tuple[str, str]:
    response = await client.post(f"{API}/auth/otp/request", json={"phone": phone})
    assert response.status_code == 202, response.text
    body = response.json()
    assert body["dev_code"], "test env must echo the OTP"
    return body["phone"], body["dev_code"]


async def login(client: httpx.AsyncClient, phone: str = "9876543210") -> dict:
    normalized, code = await request_code(client, phone)
    response = await client.post(f"{API}/auth/otp/verify", json={"phone": normalized, "code": code})
    assert response.status_code == 200, response.text
    return response.json()


def auth_header(tokens: dict) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}
