"""Vendor rules: apply once, edit your shop, run a menu, go live when approved."""

from __future__ import annotations

import re
import secrets
from typing import Any

from beanie import SortDirection

from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.geo import GeoPoint
from app.core.logging import get_logger
from app.core.security import utc_now
from app.db.ids import parse_object_id
from app.modules.catalog.models import (
    AddressLine,
    MenuCategory,
    MenuItem,
    OptionGroup,
    Restaurant,
    RestaurantStaff,
    RestaurantStatus,
)
from app.modules.catalog.schemas import MenuCategoryOut, MenuItemOut
from app.modules.catalog.service import to_card
from app.modules.partners.schemas import (
    ApplicationOut,
    CategoryIn,
    CategoryOut,
    MenuItemIn,
    MenuItemPatch,
    PartnerMenuOut,
    RestaurantApplicationIn,
    RestaurantProfileIn,
)
from app.modules.users.models import User, UserRole

log = get_logger(__name__)

MENU_EDITABLE = {RestaurantStatus.APPROVED, RestaurantStatus.LIVE, RestaurantStatus.PAUSED}


def _slugify(name: str) -> str:
    cleaned = re.sub(r"['\u2019]", "", name.lower())
    base = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
    return base or "restaurant"


async def _unique_slug(name: str) -> str:
    base = _slugify(name)
    if await Restaurant.find_one(Restaurant.slug == base) is None:
        return base
    return f"{base}-{secrets.token_hex(2)}"


def _validate_option_groups(groups: list[OptionGroup]) -> None:
    for group in groups:
        if not group.choices:
            raise AppError(
                f"Option group '{group.name}' needs at least one choice",
                code="INVALID_OPTIONS",
                status_code=422,
            )
        if group.max_select < group.min_select:
            raise AppError(
                f"Option group '{group.name}' has max_select below min_select",
                code="INVALID_OPTIONS",
                status_code=422,
            )
        if group.min_select > len(group.choices):
            raise AppError(
                f"Option group '{group.name}' asks for more choices than it offers",
                code="INVALID_OPTIONS",
                status_code=422,
            )


async def get_staff(user_id: str) -> RestaurantStaff | None:
    """First restaurant this person runs. Multi-shop switching is a later phase."""
    rows = (
        await RestaurantStaff.find(RestaurantStaff.user_id == user_id)
        .sort(("created_at", SortDirection.ASCENDING))
        .limit(1)
        .to_list()
    )
    return rows[0] if rows else None


async def require_restaurant(user: User) -> Restaurant:
    staff = await get_staff(str(user.id))
    if staff is None:
        raise NotFoundError(
            "You do not have a restaurant yet. Apply from /partner/applications first."
        )
    restaurant = await Restaurant.get(parse_object_id(staff.restaurant_id, what="Restaurant"))
    if restaurant is None:
        raise NotFoundError("Restaurant not found")
    return restaurant


def _require_menu_editable(restaurant: Restaurant) -> None:
    if restaurant.status not in MENU_EDITABLE:
        raise AppError(
            "Your menu unlocks once the application is approved",
            code="RESTAURANT_NOT_APPROVED",
            status_code=409,
            details={"status": restaurant.status.value},
        )


async def apply(user: User, payload: RestaurantApplicationIn) -> Restaurant:
    existing = await get_staff(str(user.id))
    if existing is not None:
        raise ConflictError(
            "You already have a restaurant application",
            code="APPLICATION_EXISTS",
            details={"restaurant_id": existing.restaurant_id},
        )

    restaurant = Restaurant(
        name=payload.name,
        slug=await _unique_slug(payload.name),
        owner_user_id=str(user.id),
        cuisines=payload.cuisines,
        description=payload.description,
        veg_only=payload.veg_only,
        location=GeoPoint.from_lat_lng(payload.latitude, payload.longitude),
        address=AddressLine(
            line1=payload.line1,
            line2=payload.line2,
            city=payload.city,
            pincode=payload.pincode,
        ),
        fssai_license=payload.fssai_license,
        gstin=payload.gstin,
        prep_time_min=payload.prep_time_min,
        min_order_paise=payload.min_order_paise,
        status=RestaurantStatus.APPLIED,
    )
    await restaurant.insert()

    await RestaurantStaff(
        restaurant_id=str(restaurant.id), user_id=str(user.id), role="owner"
    ).insert()

    if UserRole.PARTNER not in user.roles:
        user.roles = [*user.roles, UserRole.PARTNER]
        user.updated_at = utc_now()
        await user.save()

    log.info(
        "application_created",
        restaurant_id=str(restaurant.id),
        owner=str(user.id),
        status=restaurant.status.value,
    )
    return restaurant


def application_out(restaurant: Restaurant) -> ApplicationOut:
    return ApplicationOut(
        restaurant=to_card(restaurant),
        address=restaurant.address,
        status=restaurant.status.value,
        rejection_reason=restaurant.rejection_reason,
        can_manage_menu=restaurant.status in MENU_EDITABLE,
    )


async def update_profile(restaurant: Restaurant, payload: RestaurantProfileIn) -> Restaurant:
    if restaurant.status == RestaurantStatus.REJECTED:
        raise AppError(
            "This application was rejected, contact support",
            code="RESTAURANT_REJECTED",
            status_code=409,
        )

    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    if "open_days" in updates:
        days = sorted({int(day) for day in updates["open_days"]})
        if any(day < 0 or day > 6 for day in days):
            raise AppError(
                "open_days uses 0 for Monday through 6 for Sunday",
                code="INVALID_OPEN_DAYS",
                status_code=422,
            )
        updates["open_days"] = days

    for field, value in updates.items():
        setattr(restaurant, field, value)
    restaurant.updated_at = utc_now()
    await restaurant.save()
    return restaurant


async def set_availability(restaurant: Restaurant, override: bool | None) -> Restaurant:
    restaurant.is_open_override = override
    restaurant.updated_at = utc_now()
    await restaurant.save()
    return restaurant


async def menu(restaurant: Restaurant) -> PartnerMenuOut:
    restaurant_id = str(restaurant.id)
    categories = (
        await MenuCategory.find(MenuCategory.restaurant_id == restaurant_id)
        .sort(("sort_order", SortDirection.ASCENDING))
        .to_list()
    )
    items = (
        await MenuItem.find(MenuItem.restaurant_id == restaurant_id)
        .sort(("sort_order", SortDirection.ASCENDING))
        .to_list()
    )

    grouped: dict[str, list[MenuItemOut]] = {}
    for item in items:
        grouped.setdefault(item.category_id, []).append(
            MenuItemOut(
                id=str(item.id),
                category_id=item.category_id,
                name=item.name,
                description=item.description,
                price_paise=item.price_paise,
                veg=item.veg,
                image_key=item.image_key,
                available=item.available,
                option_groups=item.option_groups,
            )
        )

    return PartnerMenuOut(
        categories=[
            CategoryOut(id=str(c.id), name=c.name, sort_order=c.sort_order, active=c.active)
            for c in categories
        ],
        menu=[
            MenuCategoryOut(id=str(c.id), name=c.name, items=grouped.get(str(c.id), []))
            for c in categories
        ],
        available_item_count=sum(1 for item in items if item.available),
    )


async def create_category(restaurant: Restaurant, payload: CategoryIn) -> MenuCategory:
    _require_menu_editable(restaurant)
    category = MenuCategory(
        restaurant_id=str(restaurant.id), name=payload.name, sort_order=payload.sort_order
    )
    await category.insert()
    return category


async def _own_category(restaurant: Restaurant, category_id: str) -> MenuCategory:
    category = await MenuCategory.find_one(
        MenuCategory.id == parse_object_id(category_id, what="Category"),
        MenuCategory.restaurant_id == str(restaurant.id),
    )
    if category is None:
        raise NotFoundError("Category not found")
    return category


async def update_category(
    restaurant: Restaurant, category_id: str, payload: CategoryIn
) -> MenuCategory:
    _require_menu_editable(restaurant)
    category = await _own_category(restaurant, category_id)
    category.name = payload.name
    category.sort_order = payload.sort_order
    await category.save()
    return category


async def delete_category(restaurant: Restaurant, category_id: str) -> None:
    _require_menu_editable(restaurant)
    category = await _own_category(restaurant, category_id)
    item_count = await MenuItem.find(
        MenuItem.restaurant_id == str(restaurant.id), MenuItem.category_id == str(category.id)
    ).count()
    if item_count:
        raise ConflictError(
            "Move or delete the items in this category first",
            details={"item_count": item_count},
        )
    await category.delete()


async def create_item(restaurant: Restaurant, payload: MenuItemIn) -> MenuItem:
    _require_menu_editable(restaurant)
    await _own_category(restaurant, payload.category_id)
    _validate_option_groups(payload.option_groups)

    item = MenuItem(
        restaurant_id=str(restaurant.id),
        category_id=payload.category_id,
        name=payload.name,
        description=payload.description,
        price_paise=payload.price_paise,
        veg=payload.veg,
        image_key=payload.image_key,
        available=payload.available,
        option_groups=payload.option_groups,
        tags=payload.tags,
        sort_order=payload.sort_order,
    )
    await item.insert()
    return item


async def _own_item(restaurant: Restaurant, item_id: str) -> MenuItem:
    item = await MenuItem.find_one(
        MenuItem.id == parse_object_id(item_id, what="Item"),
        MenuItem.restaurant_id == str(restaurant.id),
    )
    if item is None:
        raise NotFoundError("Menu item not found")
    return item


async def update_item(restaurant: Restaurant, item_id: str, patch: MenuItemPatch) -> MenuItem:
    item = await _own_item(restaurant, item_id)
    _require_menu_editable(restaurant)
    updates: dict[str, Any] = patch.model_dump(exclude_unset=True, exclude_none=True)

    if "category_id" in updates:
        await _own_category(restaurant, updates["category_id"])
    if "option_groups" in updates:
        _validate_option_groups([OptionGroup(**g) for g in updates["option_groups"]])

    for field, value in updates.items():
        setattr(item, field, value)
    item.updated_at = utc_now()
    await item.save()
    return item


async def delete_item(restaurant: Restaurant, item_id: str) -> None:
    item = await _own_item(restaurant, item_id)
    _require_menu_editable(restaurant)
    await item.delete()
