"""Catalogue rules: who serves a point, what the feed shows, what a menu contains."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from beanie import SortDirection
from bson import ObjectId

from app.core.errors import AppError, NotFoundError
from app.core.geo import eta_minutes, is_open_at, road_distance_km
from app.core.logging import get_logger
from app.core.pricing import delivery_fee as compute_delivery_fee
from app.modules.catalog.models import (
    MenuCategory,
    MenuItem,
    OptionGroup,
    Restaurant,
    RestaurantStatus,
    ServiceabilityZone,
)
from app.modules.catalog.schemas import (
    DishHit,
    FeedOut,
    MenuCategoryOut,
    MenuItemOut,
    RestaurantCard,
    RestaurantDetailOut,
    SearchOut,
    ServiceabilityOut,
    SortKey,
    ZoneOut,
)

log = get_logger(__name__)

CANDIDATE_LIMIT = 300

VISIBLE_STATUSES = {RestaurantStatus.LIVE, RestaurantStatus.PAUSED}


def zone_out(zone: ServiceabilityZone) -> ZoneOut:
    return ZoneOut(
        id=str(zone.id),
        city=zone.city,
        name=zone.name,
        center_latitude=zone.center.latitude,
        center_longitude=zone.center.longitude,
        base_delivery_fee_paise=zone.base_delivery_fee_paise,
        per_km_fee_paise=zone.per_km_fee_paise,
        max_delivery_radius_km=zone.max_delivery_radius_km,
        active=zone.active,
    )


def delivery_fee_paise(zone: ServiceabilityZone, distance_km: float) -> int:
    return compute_delivery_fee(
        base_paise=zone.base_delivery_fee_paise,
        per_km_paise=zone.per_km_fee_paise,
        distance_km=distance_km,
    )


def is_open_now(restaurant: Restaurant) -> bool:
    if restaurant.is_open_override is not None:
        return restaurant.is_open_override
    return is_open_at(
        opens_at=restaurant.opens_at,
        closes_at=restaurant.closes_at,
        open_days=restaurant.open_days,
    )


async def find_zone(latitude: float, longitude: float) -> ServiceabilityZone | None:
    query: dict[str, Any] = {
        "active": True,
        "boundary": {
            "$geoIntersects": {"$geometry": {"type": "Point", "coordinates": [longitude, latitude]}}
        },
    }
    return await ServiceabilityZone.find_one(query)


async def check_serviceability(latitude: float, longitude: float) -> ServiceabilityOut:
    zone = await find_zone(latitude, longitude)
    if zone is None:
        return ServiceabilityOut(
            serviceable=False,
            message="We do not deliver to this address yet",
        )

    live = await Restaurant.find(
        Restaurant.status == RestaurantStatus.LIVE,
        Restaurant.zone_id == str(zone.id),
    ).to_list()
    nearest = min(
        (
            road_distance_km(latitude, longitude, r.location.latitude, r.location.longitude)
            for r in live
        ),
        default=0.0,
    )
    return ServiceabilityOut(
        serviceable=True,
        zone=zone_out(zone),
        eta_min=eta_minutes(nearest, 25) if live else None,
        delivery_fee_paise=delivery_fee_paise(zone, nearest),
        restaurant_count=len(live),
    )


async def list_active_zones() -> list[ZoneOut]:
    zones = await ServiceabilityZone.find(ServiceabilityZone.active == True).to_list()  # noqa: E712
    return [zone_out(zone) for zone in zones]


def to_card(
    restaurant: Restaurant,
    zone: ServiceabilityZone | None = None,
    distance_km: float | None = None,
) -> RestaurantCard:
    fee = delivery_fee_paise(zone, distance_km) if zone and distance_km is not None else None
    return RestaurantCard(
        id=str(restaurant.id),
        name=restaurant.name,
        slug=restaurant.slug,
        cuisines=restaurant.cuisines,
        description=restaurant.description,
        veg_only=restaurant.veg_only,
        rating_avg=restaurant.rating_avg,
        rating_count=restaurant.rating_count,
        prep_time_min=restaurant.prep_time_min,
        min_order_paise=restaurant.min_order_paise,
        packaging_fee_paise=restaurant.packaging_fee_paise,
        image_key=restaurant.image_key,
        is_open=is_open_now(restaurant),
        opens_at=restaurant.opens_at,
        closes_at=restaurant.closes_at,
        distance_km=distance_km,
        eta_min=(
            eta_minutes(distance_km, restaurant.prep_time_min) if distance_km is not None else None
        ),
        delivery_fee_paise=fee,
    )


async def feed(
    latitude: float,
    longitude: float,
    *,
    cuisine: str | None = None,
    veg_only: bool = False,
    min_rating: float | None = None,
    sort: SortKey = "distance",
    limit: int = 20,
) -> FeedOut:
    zone = await find_zone(latitude, longitude)
    if zone is None:
        return FeedOut(serviceable=False, message="We do not deliver to this address yet")

    candidates = (
        await Restaurant.find(
            Restaurant.status == RestaurantStatus.LIVE,
            Restaurant.zone_id == str(zone.id),
        )
        .limit(CANDIDATE_LIMIT)
        .to_list()
    )

    cards: list[RestaurantCard] = []
    cuisine_key = (cuisine or "").strip().lower()
    for restaurant in candidates:
        distance = road_distance_km(
            latitude, longitude, restaurant.location.latitude, restaurant.location.longitude
        )
        if distance > zone.max_delivery_radius_km:
            continue
        if cuisine_key and cuisine_key not in {c.lower() for c in restaurant.cuisines}:
            continue
        if veg_only and not restaurant.veg_only:
            continue
        if min_rating is not None and restaurant.rating_avg < min_rating:
            continue
        cards.append(to_card(restaurant, zone, distance))

    # Closed kitchens stay visible but rank below the open ones.
    # A kitchen next door has distance 0.0, which is a real value and must sort
    # first, so compare against None rather than using `or`.
    def _distance(card: RestaurantCard) -> float:
        return card.distance_km if card.distance_km is not None else 999.0

    def _eta(card: RestaurantCard) -> int:
        return card.eta_min if card.eta_min is not None else 999

    if sort == "rating":
        cards.sort(key=lambda c: (not c.is_open, -c.rating_avg, _distance(c)))
    elif sort == "eta":
        cards.sort(key=lambda c: (not c.is_open, _eta(c), _distance(c)))
    else:
        cards.sort(key=lambda c: (not c.is_open, _distance(c)))

    return FeedOut(
        serviceable=True,
        zone=zone_out(zone),
        restaurants=cards[:limit],
        count=len(cards),
        total_count=len(candidates),
    )


async def get_restaurant(slug: str) -> Restaurant:
    restaurant = await Restaurant.find_one(Restaurant.slug == slug)
    if restaurant is None or restaurant.status not in VISIBLE_STATUSES:
        raise NotFoundError("Restaurant not found")
    return restaurant


async def restaurant_detail(
    slug: str, latitude: float | None, longitude: float | None
) -> RestaurantDetailOut:
    restaurant = await get_restaurant(slug)

    zone = await ServiceabilityZone.get(restaurant.zone_id) if restaurant.zone_id else None
    if latitude is None or longitude is None:
        if zone is None:
            distance = None
        else:
            latitude, longitude = zone.center.latitude, zone.center.longitude
            distance = road_distance_km(
                latitude, longitude, restaurant.location.latitude, restaurant.location.longitude
            )
    else:
        distance = road_distance_km(
            latitude, longitude, restaurant.location.latitude, restaurant.location.longitude
        )

    categories = (
        await MenuCategory.find(
            MenuCategory.restaurant_id == str(restaurant.id),
            MenuCategory.active == True,  # noqa: E712
        )
        .sort(("sort_order", SortDirection.ASCENDING))
        .to_list()
    )
    items = (
        await MenuItem.find(MenuItem.restaurant_id == str(restaurant.id))
        .sort(("sort_order", SortDirection.ASCENDING))
        .to_list()
    )

    grouped: dict[str, list[MenuItemOut]] = defaultdict(list)
    for item in items:
        grouped[item.category_id].append(_item_out(item))

    menu = [
        MenuCategoryOut(id=str(category.id), name=category.name, items=grouped[str(category.id)])
        for category in categories
    ]
    menu = [section for section in menu if section.items]

    return RestaurantDetailOut(
        restaurant=to_card(restaurant, zone, distance),
        address=restaurant.address,
        categories=menu,
        item_count=len(items),
    )


def _item_out(item: MenuItem) -> MenuItemOut:
    return MenuItemOut(
        id=str(item.id),
        category_id=item.category_id,
        name=item.name,
        description=item.description,
        price_paise=item.price_paise,
        veg=item.veg,
        image_key=item.image_key,
        available=item.available,
        option_groups=[OptionGroup(**group.model_dump()) for group in item.option_groups],
    )


async def search(query: str, latitude: float, longitude: float, *, limit: int = 10) -> SearchOut:
    text = query.strip()
    if len(text) < 2:
        raise AppError(
            "Type at least two characters to search", code="SEARCH_TOO_SHORT", status_code=422
        )

    zone = await find_zone(latitude, longitude)
    restaurant_hits = (
        await Restaurant.find({"$text": {"$search": text}, "status": RestaurantStatus.LIVE})
        .limit(limit)
        .to_list()
    )

    cards: list[RestaurantCard] = []
    seen: dict[str, Restaurant] = {}
    for restaurant in restaurant_hits:
        distance = road_distance_km(
            latitude, longitude, restaurant.location.latitude, restaurant.location.longitude
        )
        cards.append(to_card(restaurant, zone, distance))
        seen[str(restaurant.id)] = restaurant

    item_hits = (
        await MenuItem.find({"$text": {"$search": text}, "available": True})
        .limit(limit * 2)
        .to_list()
    )
    missing = {item.restaurant_id for item in item_hits} - set(seen)
    if missing:
        object_ids = [ObjectId(rid) for rid in missing]
        for restaurant in await Restaurant.find({"_id": {"$in": object_ids}}).to_list():
            seen[str(restaurant.id)] = restaurant

    dishes: list[DishHit] = []
    for item in item_hits:
        matched = seen.get(item.restaurant_id)
        if matched is None or matched.status != RestaurantStatus.LIVE:
            continue
        dishes.append(
            DishHit(
                id=str(item.id),
                name=item.name,
                price_paise=item.price_paise,
                veg=item.veg,
                available=item.available,
                restaurant_id=str(matched.id),
                restaurant_name=matched.name,
                restaurant_slug=matched.slug,
            )
        )

    return SearchOut(query=text, restaurants=cards, dishes=dishes)


async def cuisine_counts() -> list[dict[str, Any]]:
    pipeline: list[dict[str, Any]] = [
        {"$match": {"status": RestaurantStatus.LIVE}},
        {"$unwind": "$cuisines"},
        {"$group": {"_id": "$cuisines", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    cursor = await Restaurant.get_pymongo_collection().aggregate(pipeline)
    rows = await cursor.to_list(length=100)
    return [{"name": row["_id"], "restaurant_count": row["count"]} for row in rows]
