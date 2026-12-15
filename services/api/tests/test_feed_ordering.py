"""Feed ordering must survive a restaurant with zero distance."""

from __future__ import annotations

import httpx

from tests.factories import INSIDE, create_restaurant, create_user, create_zone
from tests.helpers import API


async def test_nearest_kitchen_sorts_first_even_at_zero_distance(
    client: httpx.AsyncClient,
) -> None:
    owner = await create_user()
    zone = await create_zone()
    # Exactly the customer point: distance is 0.0, which is falsy in Python.
    await create_restaurant(
        owner=owner,
        zone=zone,
        name="At My Door",
        slug="at-my-door",
        latitude=INSIDE[0],
        longitude=INSIDE[1],
    )
    other = await create_user(phone="+919876500009")
    await create_restaurant(
        owner=other,
        zone=zone,
        name="A Bit Away",
        slug="a-bit-away",
        latitude=18.5700,
        longitude=73.7900,
    )

    body = (
        await client.get(f"{API}/restaurants", params={"lat": INSIDE[0], "lng": INSIDE[1]})
    ).json()
    assert [card["slug"] for card in body["restaurants"]] == ["at-my-door", "a-bit-away"]
    assert body["restaurants"][0]["distance_km"] == 0.0
