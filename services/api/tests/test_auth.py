"""The login contract: OTP, tokens, rotation and reuse detection."""

from __future__ import annotations

import httpx

from tests.helpers import API, auth_header, login, request_code


async def test_otp_request_normalizes_the_phone(client: httpx.AsyncClient) -> None:
    response = await client.post(f"{API}/auth/otp/request", json={"phone": "98765 43210"})
    assert response.status_code == 202
    body = response.json()
    assert body["phone"] == "+919876543210"
    assert body["expires_in"] == 300
    assert len(body["dev_code"]) == 6


async def test_invalid_phone_is_rejected(client: httpx.AsyncClient) -> None:
    response = await client.post(f"{API}/auth/otp/request", json={"phone": "12345"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_PHONE"


async def test_wrong_code_burns_an_attempt(client: httpx.AsyncClient) -> None:
    phone, _ = await request_code(client)
    response = await client.post(f"{API}/auth/otp/verify", json={"phone": phone, "code": "000000"})
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "OTP_INVALID"
    assert body["error"]["details"]["attempts_remaining"] == 4


async def test_login_creates_a_customer(client: httpx.AsyncClient) -> None:
    tokens = await login(client)
    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == 900
    assert tokens["user"]["roles"] == ["customer"]
    assert tokens["user"]["phone"] == "+919876543210"
    assert tokens["refresh_token"]


async def test_me_requires_a_token(client: httpx.AsyncClient) -> None:
    response = await client.get(f"{API}/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"


async def test_me_returns_the_profile(client: httpx.AsyncClient) -> None:
    tokens = await login(client)
    response = await client.get(f"{API}/me", headers=auth_header(tokens))
    assert response.status_code == 200
    assert response.json()["id"] == tokens["user"]["id"]

    patched = await client.patch(
        f"{API}/me", headers=auth_header(tokens), json={"name": "Srujan Zanjal"}
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Srujan Zanjal"


async def test_a_code_works_only_once(client: httpx.AsyncClient) -> None:
    phone, code = await request_code(client)
    first = await client.post(f"{API}/auth/otp/verify", json={"phone": phone, "code": code})
    assert first.status_code == 200

    second = await client.post(f"{API}/auth/otp/verify", json={"phone": phone, "code": code})
    assert second.status_code == 400
    assert second.json()["error"]["code"] == "OTP_NOT_FOUND"


async def test_expired_code_is_refused(client: httpx.AsyncClient) -> None:
    from datetime import timedelta

    from app.core.security import utc_now
    from app.modules.auth.models import OtpRequest

    phone, code = await request_code(client)
    otp = await OtpRequest.find_one(OtpRequest.phone == phone)
    assert otp is not None
    otp.expires_at = utc_now() - timedelta(seconds=1)
    await otp.save()

    response = await client.post(f"{API}/auth/otp/verify", json={"phone": phone, "code": code})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "OTP_EXPIRED"


async def test_refresh_rotates_the_token(client: httpx.AsyncClient) -> None:
    tokens = await login(client)
    old_refresh = tokens["refresh_token"]

    rotated = await client.post(f"{API}/auth/refresh", json={"refresh_token": old_refresh})
    assert rotated.status_code == 200
    new_tokens = rotated.json()
    assert new_tokens["refresh_token"] != old_refresh

    me = await client.get(f"{API}/me", headers=auth_header(new_tokens))
    assert me.status_code == 200

    replay = await client.post(f"{API}/auth/refresh", json={"refresh_token": old_refresh})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "SESSION_REVOKED"


async def test_reusing_a_rotated_token_kills_the_family(client: httpx.AsyncClient) -> None:
    tokens = await login(client)
    first = await client.post(
        f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert first.status_code == 200
    second_refresh = first.json()["refresh_token"]

    replay = await client.post(
        f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert replay.status_code == 401

    victim = await client.post(f"{API}/auth/refresh", json={"refresh_token": second_refresh})
    assert victim.status_code == 401
    assert victim.json()["error"]["code"] == "SESSION_REVOKED"


async def test_logout_revokes_the_session(client: httpx.AsyncClient) -> None:
    tokens = await login(client)
    response = await client.post(
        f"{API}/auth/logout", json={"refresh_token": tokens["refresh_token"]}
    )
    assert response.status_code == 200
    assert response.json()["revoked"] == 1

    after = await client.post(
        f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert after.status_code == 401


async def test_otp_requests_are_rate_limited(client: httpx.AsyncClient) -> None:
    for _ in range(3):
        response = await client.post(f"{API}/auth/otp/request", json={"phone": "9000000001"})
        assert response.status_code == 202

    blocked = await client.post(f"{API}/auth/otp/request", json={"phone": "9000000001"})
    assert blocked.status_code == 429
    body = blocked.json()
    assert body["error"]["code"] == "RATE_LIMITED"
    assert int(blocked.headers["Retry-After"]) > 0


async def test_a_tampered_token_is_refused(client: httpx.AsyncClient) -> None:
    response = await client.get(f"{API}/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_INVALID"
