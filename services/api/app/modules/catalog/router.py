"""Public catalogue routes: the feed, a restaurant page, search, cuisines."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Query

from app.modules.catalog import service
from app.modules.catalog.schemas import (
    FeedOut,
    RestaurantDetailOut,
    SearchOut,
    SortKey,
)

router = APIRouter(tags=["catalog"])


@router.get("/restaurants", response_model=FeedOut, summary="Home feed for a point")
async def list_restaurants(
    lat: Annotated[float, Query(ge=-90, le=90, description="Customer latitude")],
    lng: Annotated[float, Query(ge=-180, le=180, description="Customer longitude")],
    cuisine: str | None = None,
    veg: bool = False,
    min_rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    sort: SortKey = "distance",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> FeedOut:
    return await service.feed(
        lat,
        lng,
        cuisine=cuisine,
        veg_only=veg,
        min_rating=min_rating,
        sort=sort,
        limit=limit,
    )


@router.get("/restaurants/{slug}", response_model=RestaurantDetailOut, summary="Menu by slug")
async def restaurant_detail(
    slug: str,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
) -> RestaurantDetailOut:
    return await service.restaurant_detail(slug, lat, lng)


@router.get("/search", response_model=SearchOut, summary="Restaurants and dishes")
async def search(
    q: Annotated[str, Query(min_length=1, max_length=80)],
    lat: Annotated[float, Query(ge=-90, le=90)],
    lng: Annotated[float, Query(ge=-180, le=180)],
    limit: Annotated[int, Query(ge=1, le=25)] = 10,
) -> SearchOut:
    return await service.search(q, lat, lng, limit=limit)


@router.get("/cuisines", response_model=list[dict[str, Any]], summary="Cuisine rail")
async def cuisines() -> list[dict[str, Any]]:
    return await service.cuisine_counts()
