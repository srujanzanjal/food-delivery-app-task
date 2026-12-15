"""Cart rules: resolve options against the live menu, then price from one engine."""

from __future__ import annotations

import secrets

from fastapi import Request

from app.core.config import Settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.geo import road_distance_km
from app.core.logging import get_logger
from app.core.pricing import PricingBreakdown, compute_breakdown, delivery_fee
from app.core.security import utc_now
from app.db.ids import parse_object_id
from app.modules.cart.models import Cart, CartItem, ChosenOption
from app.modules.cart.schemas import AddItemIn, CartOut, OptionIn, QuoteOut
from app.modules.catalog.models import MenuItem, Restaurant, RestaurantStatus, ServiceabilityZone
from app.modules.catalog.service import is_open_now

log = get_logger(__name__)

DEVICE_COOKIE = "fd_device"


def device_owner_id(request: Request) -> str:
    """Cart identity for a guest: a header for server calls, a cookie for the browser."""
    raw = request.headers.get("x-device-id") or request.cookies.get(DEVICE_COOKIE)
    if not raw:
        raise AppError(
            "A device id is required to keep a cart",
            code="DEVICE_ID_REQUIRED",
            status_code=400,
        )
    cleaned = raw.strip()
    if not 8 <= len(cleaned) <= 64 or not all(c.isalnum() or c in "-_" for c in cleaned):
        raise AppError("Device id is not valid", code="DEVICE_ID_INVALID", status_code=400)
    return cleaned


def resolve_options(item: MenuItem, chosen: list[OptionIn]) -> list[ChosenOption]:
    """Every group must get between its minimum and maximum picks, from real choices."""
    if not item.option_groups and chosen:
        raise AppError(
            "This item has no options to choose", code="INVALID_OPTIONS", status_code=422
        )

    grouped: dict[str, list[str]] = {}
    for option in chosen:
        grouped.setdefault(option.group, []).append(option.choice)

    resolved: list[ChosenOption] = []
    for group in item.option_groups:
        picks = grouped.pop(group.name, [])
        if len(picks) < group.min_select:
            raise AppError(
                f"Choose {group.min_select} for {group.name}",
                code="OPTIONS_REQUIRED",
                status_code=422,
                details={"group": group.name, "min_select": group.min_select},
            )
        if len(picks) > group.max_select:
            raise AppError(
                f"Choose at most {group.max_select} for {group.name}",
                code="TOO_MANY_OPTIONS",
                status_code=422,
                details={"group": group.name, "max_select": group.max_select},
            )
        for pick in picks:
            match = next((choice for choice in group.choices if choice.name == pick), None)
            if match is None:
                raise AppError(
                    f"{pick} is not a choice for {group.name}",
                    code="INVALID_OPTIONS",
                    status_code=422,
                    details={"group": group.name},
                )
            resolved.append(
                ChosenOption(group=group.name, choice=match.name, delta_paise=match.delta_paise)
            )

    if grouped:
        raise AppError(
            "Unknown option group",
            code="INVALID_OPTIONS",
            status_code=422,
            details={"groups": sorted(grouped)},
        )
    return resolved


async def load_menu_item(menu_item_id: str) -> tuple[MenuItem, Restaurant]:
    item = await MenuItem.get(parse_object_id(menu_item_id, what="Item"))
    if item is None:
        raise NotFoundError("Menu item not found")

    restaurant = await Restaurant.get(parse_object_id(item.restaurant_id, what="Restaurant"))
    if restaurant is None or restaurant.status != RestaurantStatus.LIVE:
        raise ConflictError(
            "This restaurant is not taking orders right now",
            code="RESTAURANT_UNAVAILABLE",
        )
    return item, restaurant


async def get_cart(owner_id: str) -> Cart | None:
    return await Cart.find_one(Cart.owner_id == owner_id)


async def require_cart(owner_id: str) -> Cart:
    cart = await get_cart(owner_id)
    if cart is None or not cart.items:
        raise NotFoundError("Your cart is empty", code="CART_NOT_FOUND")
    return cart


async def add_item(owner_id: str, payload: AddItemIn, settings: Settings) -> Cart:
    item, restaurant = await load_menu_item(payload.menu_item_id)
    if not item.available:
        raise ConflictError(
            "That dish just sold out", code="ITEM_UNAVAILABLE", details={"item": item.name}
        )
    if not is_open_now(restaurant):
        raise ConflictError("This restaurant is closed right now", code="RESTAURANT_CLOSED")

    options = resolve_options(item, payload.options)
    unit_price = item.price_paise + sum(option.delta_paise for option in options)
    if unit_price <= 0:
        raise AppError(
            "Option choices make this price invalid", code="INVALID_PRICE", status_code=422
        )

    cart = await get_cart(owner_id)
    if cart is None:
        cart = Cart(owner_id=owner_id, restaurant_id=str(restaurant.id))
    elif cart.restaurant_id != str(restaurant.id) and cart.items:
        raise ConflictError(
            "Your cart has dishes from another restaurant. Clear it to start a new one.",
            code="CART_RESTAURANT_MISMATCH",
            details={
                "cart_restaurant_id": cart.restaurant_id,
                "requested_restaurant_id": str(restaurant.id),
            },
        )

    signature = cart.line_signature(str(item.id), options)
    existing = next(
        (
            line
            for line in cart.items
            if cart.line_signature(line.menu_item_id, line.options) == signature
        ),
        None,
    )

    if existing is not None:
        quantity = existing.quantity + payload.quantity
        if quantity > settings.cart_max_quantity:
            raise AppError(
                f"You can order at most {settings.cart_max_quantity} of one dish",
                code="QUANTITY_LIMIT",
                status_code=422,
            )
        existing.quantity = quantity
        existing.line_total_paise = existing.unit_price_paise * quantity
    else:
        cart.items.append(
            CartItem(
                line_id=secrets.token_hex(8),
                menu_item_id=str(item.id),
                name=item.name,
                unit_price_paise=unit_price,
                quantity=payload.quantity,
                options=options,
                line_total_paise=unit_price * payload.quantity,
                veg=item.veg,
                image_key=item.image_key,
            )
        )

    cart.restaurant_id = str(restaurant.id)
    cart.updated_at = utc_now()
    await cart.save()
    log.info("cart_item_added", owner=owner_id, item=str(item.id), quantity=payload.quantity)
    return cart


async def update_line(owner_id: str, line_id: str, quantity: int) -> Cart:
    cart = await require_cart(owner_id)
    line = next((entry for entry in cart.items if entry.line_id == line_id), None)
    if line is None:
        raise NotFoundError("That line is not in your cart")

    if quantity == 0:
        cart.items = [entry for entry in cart.items if entry.line_id != line_id]
    else:
        line.quantity = quantity
        line.line_total_paise = line.unit_price_paise * quantity

    cart.updated_at = utc_now()
    await cart.save()
    return cart


async def clear(owner_id: str) -> bool:
    cart = await get_cart(owner_id)
    if cart is None:
        return False
    await cart.delete()
    return True


async def price_cart(
    *,
    items: list[CartItem],
    restaurant: Restaurant,
    zone: ServiceabilityZone | None,
    latitude: float | None,
    longitude: float | None,
    settings: Settings,
) -> PricingBreakdown:
    """The one place a cart becomes money. Orders call this again before saving."""
    if latitude is not None and longitude is not None:
        distance = road_distance_km(
            latitude, longitude, restaurant.location.latitude, restaurant.location.longitude
        )
    elif zone is not None:
        distance = road_distance_km(
            zone.center.latitude,
            zone.center.longitude,
            restaurant.location.latitude,
            restaurant.location.longitude,
        )
    else:
        distance = 0.0

    fee = (
        delivery_fee(
            base_paise=zone.base_delivery_fee_paise,
            per_km_paise=zone.per_km_fee_paise,
            distance_km=distance,
        )
        if zone is not None
        else 0
    )

    return compute_breakdown(
        item_total_paise=sum(line.line_total_paise for line in items),
        packaging_paise=restaurant.packaging_fee_paise,
        delivery_fee_paise=fee,
        platform_fee_paise=settings.platform_fee_paise,
        distance_km=distance,
        minimum_order_paise=restaurant.min_order_paise,
        gst_food_pct=settings.gst_food_pct,
        gst_fee_pct=settings.gst_fee_pct,
    )


async def zone_for(restaurant: Restaurant) -> ServiceabilityZone | None:
    if not restaurant.zone_id:
        return None
    return await ServiceabilityZone.get(parse_object_id(restaurant.zone_id, what="Zone"))


async def build_view(
    cart: Cart,
    *,
    latitude: float | None,
    longitude: float | None,
    settings: Settings,
) -> CartOut:
    restaurant = await Restaurant.get(parse_object_id(cart.restaurant_id, what="Restaurant"))
    if restaurant is None:
        raise NotFoundError("Restaurant not found")

    zone = await zone_for(restaurant)
    breakdown = await price_cart(
        items=cart.items,
        restaurant=restaurant,
        zone=zone,
        latitude=latitude,
        longitude=longitude,
        settings=settings,
    )

    return CartOut(
        cart_id=str(cart.id),
        restaurant_id=str(restaurant.id),
        restaurant_name=restaurant.name,
        restaurant_slug=restaurant.slug,
        restaurant_is_open=is_open_now(restaurant),
        items=cart.items,
        item_count=sum(line.quantity for line in cart.items),
        quote=QuoteOut(
            restaurant_id=str(restaurant.id),
            restaurant_name=restaurant.name,
            item_count=sum(line.quantity for line in cart.items),
            breakdown=breakdown,
        ),
    )
