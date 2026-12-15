"""Admin actions on vendors: approve, reject, publish, reassign a zone."""

from __future__ import annotations

from typing import Any

from beanie import SortDirection

from app.core.errors import AppError, NotFoundError
from app.core.logging import get_logger
from app.core.security import utc_now
from app.db.ids import parse_object_id
from app.modules.catalog.models import MenuItem, Restaurant, RestaurantStatus, ServiceabilityZone
from app.modules.users.models import User

log = get_logger(__name__)


async def get_restaurant_or_404(restaurant_id: str) -> Restaurant:
    restaurant = await Restaurant.get(parse_object_id(restaurant_id, what="Restaurant"))
    if restaurant is None:
        raise NotFoundError("Restaurant not found")
    return restaurant


async def list_restaurants(status: str | None, limit: int) -> list[dict[str, Any]]:
    query = {}
    if status:
        if status not in {s.value for s in RestaurantStatus}:
            raise AppError(
                "Unknown status filter",
                code="INVALID_STATUS",
                status_code=422,
                details={"allowed": [s.value for s in RestaurantStatus]},
            )
        query["status"] = status

    restaurants = (
        await Restaurant.find(query)
        .sort(("created_at", SortDirection.DESCENDING))
        .limit(limit)
        .to_list()
    )

    owner_ids = {r.owner_user_id for r in restaurants}
    owners: dict[str, User] = {}
    for owner_id in owner_ids:
        parsed = parse_object_id(owner_id)
        if parsed is None:
            continue
        owner = await User.get(parsed)
        if owner is not None:
            owners[owner_id] = owner

    rows: list[dict[str, Any]] = []
    for restaurant in restaurants:
        owner = owners.get(restaurant.owner_user_id)
        item_count = await MenuItem.find(MenuItem.restaurant_id == str(restaurant.id)).count()
        rows.append(
            {
                "id": str(restaurant.id),
                "name": restaurant.name,
                "slug": restaurant.slug,
                "status": restaurant.status.value,
                "owner_user_id": restaurant.owner_user_id,
                "owner_phone": owner.phone if owner else None,
                "cuisines": restaurant.cuisines,
                "address": restaurant.address.model_dump(),
                "fssai_license": restaurant.fssai_license,
                "gstin": restaurant.gstin,
                "zone_id": restaurant.zone_id,
                "commission_pct": restaurant.commission_pct,
                "menu_item_count": item_count,
                "rejection_reason": restaurant.rejection_reason,
                "created_at": restaurant.created_at,
                "approved_at": restaurant.approved_at,
            }
        )
    return rows


async def approve(
    restaurant_id: str, *, zone_id: str | None, commission_pct: float | None
) -> Restaurant:
    restaurant = await get_restaurant_or_404(restaurant_id)
    if restaurant.status != RestaurantStatus.APPLIED:
        raise AppError(
            "Only a new application can be approved",
            code="INVALID_TRANSITION",
            status_code=409,
            details={"status": restaurant.status.value},
        )

    if zone_id is not None:
        zone = await ServiceabilityZone.get(parse_object_id(zone_id, what="Zone"))
        if zone is None:
            raise NotFoundError("Zone not found")
        restaurant.zone_id = str(zone.id)
    if commission_pct is not None:
        restaurant.commission_pct = commission_pct

    restaurant.status = RestaurantStatus.APPROVED
    restaurant.approved_at = utc_now()
    restaurant.rejection_reason = None
    restaurant.updated_at = utc_now()
    await restaurant.save()
    log.info("restaurant_approved", restaurant_id=str(restaurant.id))
    return restaurant


async def reject(restaurant_id: str, reason: str) -> Restaurant:
    restaurant = await get_restaurant_or_404(restaurant_id)
    if restaurant.status not in {RestaurantStatus.APPLIED, RestaurantStatus.APPROVED}:
        raise AppError(
            "This vendor cannot be rejected in its current state",
            code="INVALID_TRANSITION",
            status_code=409,
            details={"status": restaurant.status.value},
        )
    restaurant.status = RestaurantStatus.REJECTED
    restaurant.rejection_reason = reason
    restaurant.updated_at = utc_now()
    await restaurant.save()
    log.info("restaurant_rejected", restaurant_id=str(restaurant.id))
    return restaurant


async def publish(restaurant_id: str) -> Restaurant:
    """Go live: needs a zone and at least one available dish."""
    restaurant = await get_restaurant_or_404(restaurant_id)
    if restaurant.status not in {RestaurantStatus.APPROVED, RestaurantStatus.PAUSED}:
        raise AppError(
            "Approve the vendor before publishing",
            code="INVALID_TRANSITION",
            status_code=409,
            details={"status": restaurant.status.value},
        )
    if not restaurant.zone_id:
        raise AppError(
            "Assign a delivery zone before publishing",
            code="ZONE_REQUIRED",
            status_code=409,
        )

    available_items = await MenuItem.find(
        MenuItem.restaurant_id == str(restaurant.id),
        MenuItem.available == True,  # noqa: E712
    ).count()
    if available_items == 0:
        raise AppError(
            "The menu has no available dishes yet",
            code="MENU_EMPTY",
            status_code=409,
        )

    restaurant.status = RestaurantStatus.LIVE
    restaurant.updated_at = utc_now()
    await restaurant.save()
    log.info("restaurant_live", restaurant_id=str(restaurant.id), items=available_items)
    return restaurant


async def patch(
    restaurant_id: str,
    *,
    zone_id: str | None = None,
    commission_pct: float | None = None,
    pause: bool | None = None,
) -> Restaurant:
    restaurant = await get_restaurant_or_404(restaurant_id)

    if zone_id is not None:
        zone = await ServiceabilityZone.get(parse_object_id(zone_id, what="Zone"))
        if zone is None:
            raise NotFoundError("Zone not found")
        restaurant.zone_id = str(zone.id)

    if commission_pct is not None:
        restaurant.commission_pct = commission_pct

    if pause is not None:
        if pause and restaurant.status == RestaurantStatus.LIVE:
            restaurant.status = RestaurantStatus.PAUSED
        elif not pause and restaurant.status == RestaurantStatus.PAUSED:
            restaurant.status = RestaurantStatus.LIVE

    restaurant.updated_at = utc_now()
    await restaurant.save()
    return restaurant
