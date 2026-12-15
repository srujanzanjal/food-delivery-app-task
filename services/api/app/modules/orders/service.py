"""Order placement: freeze the cart, price it again, then save an immutable order."""

from __future__ import annotations

from beanie import SortDirection
from pymongo import ReturnDocument

from app.core.config import Settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.geo import eta_minutes
from app.core.logging import get_logger
from app.core.security import generate_otp, utc_now
from app.db.ids import parse_object_id
from app.modules.cart import service as cart_service
from app.modules.catalog.models import Restaurant, RestaurantStatus
from app.modules.catalog.service import is_open_now
from app.modules.orders.models import (
    Counter,
    IdempotencyRecord,
    Order,
    OrderAddress,
    OrderItem,
    OrderPricing,
    OrderStatus,
    PaymentMethod,
    TimelineEntry,
)
from app.modules.orders.schemas import PlaceOrderIn
from app.modules.users.models import Address, User

log = get_logger(__name__)

IDEMPOTENCY_ROUTE = "POST /orders"


async def next_order_number() -> str:
    collection = Counter.get_pymongo_collection()
    document = await collection.find_one_and_update(
        {"name": "order"},
        {"$inc": {"value": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    if document is None:  # pragma: no cover - an upsert always returns the document
        raise AppError(
            "Could not allocate an order number", code="ORDER_NUMBER_FAILED", status_code=500
        )
    value = int(document["value"])
    return f"FD-{utc_now():%y%m}-{value:05d}"


async def _replay(key: str, user_id: str) -> Order | None:
    record = await IdempotencyRecord.find_one(
        IdempotencyRecord.key == key,
        IdempotencyRecord.user_id == user_id,
        IdempotencyRecord.route == IDEMPOTENCY_ROUTE,
    )
    if record is None:
        return None
    order_id = record.response.get("order_id")
    if not order_id:
        return None
    order = await Order.get(parse_object_id(order_id, what="Order"))
    if order is not None:
        log.info("order_replayed", order_id=order_id, key=key)
    return order


async def _remember(key: str, user_id: str, order: Order) -> None:
    try:
        await IdempotencyRecord(
            key=key, user_id=user_id, route=IDEMPOTENCY_ROUTE, response={"order_id": str(order.id)}
        ).insert()
    except Exception:  # noqa: BLE001 - a duplicate record means the order already exists
        log.warning("idempotency_record_exists", key=key)


async def place_order(
    user: User,
    *,
    payload: PlaceOrderIn,
    device_id: str,
    settings: Settings,
    idempotency_key: str | None,
) -> Order:
    user_id = str(user.id)

    if idempotency_key:
        replayed = await _replay(idempotency_key, user_id)
        if replayed is not None:
            return replayed

    cart = await cart_service.require_cart(device_id)
    if not cart.items:
        raise NotFoundError("Your cart is empty", code="CART_NOT_FOUND")

    address = await Address.find_one(
        Address.id == parse_object_id(payload.address_id, what="Address"),
        Address.user_id == user_id,
    )
    if address is None:
        raise NotFoundError("Delivery address not found")

    restaurant = await Restaurant.get(parse_object_id(cart.restaurant_id, what="Restaurant"))
    if restaurant is None or restaurant.status != RestaurantStatus.LIVE:
        raise ConflictError(
            "This restaurant is not taking orders right now", code="RESTAURANT_UNAVAILABLE"
        )
    if not is_open_now(restaurant):
        raise ConflictError("This restaurant is closed right now", code="RESTAURANT_CLOSED")

    zone = await cart_service.zone_for(restaurant)
    breakdown = await cart_service.price_cart(
        items=cart.items,
        restaurant=restaurant,
        zone=zone,
        latitude=address.location.latitude,
        longitude=address.location.longitude,
        settings=settings,
    )

    if not breakdown.meets_minimum:
        raise AppError(
            f"Minimum order is {breakdown.minimum_order_paise // 100} rupees",
            code="MIN_ORDER_NOT_MET",
            status_code=400,
            details={"shortfall_paise": breakdown.shortfall_paise},
        )
    if breakdown.total_paise > settings.cod_max_paise:
        raise AppError(
            "Cash on delivery is not available for this amount",
            code="COD_LIMIT_EXCEEDED",
            status_code=400,
            details={"cod_max_paise": settings.cod_max_paise},
        )

    now = utc_now()
    order = Order(
        order_number=await next_order_number(),
        user_id=user_id,
        restaurant_id=str(restaurant.id),
        restaurant_name=restaurant.name,
        status=OrderStatus.PLACED,
        items=[
            OrderItem(
                menu_item_id=line.menu_item_id,
                name=line.name,
                unit_price_paise=line.unit_price_paise,
                quantity=line.quantity,
                options=line.options,
                line_total_paise=line.line_total_paise,
                veg=line.veg,
            )
            for line in cart.items
        ],
        pricing=OrderPricing(
            item_total_paise=breakdown.item_total_paise,
            packaging_paise=breakdown.packaging_paise,
            delivery_fee_paise=breakdown.delivery_fee_paise,
            platform_fee_paise=breakdown.platform_fee_paise,
            tax_paise=breakdown.tax_paise,
            total_paise=breakdown.total_paise,
            distance_km=breakdown.distance_km,
        ),
        address=OrderAddress(
            label=address.label,
            line1=address.line1,
            line2=address.line2,
            city=address.city,
            pincode=address.pincode,
            latitude=address.location.latitude,
            longitude=address.location.longitude,
            instructions=address.instructions,
        ),
        payment_method=PaymentMethod.COD,
        delivery_otp=generate_otp(4),
        eta_minutes=eta_minutes(breakdown.distance_km, restaurant.prep_time_min),
        notes=payload.notes,
        timeline=[
            TimelineEntry(
                at=now,
                event=OrderStatus.PLACED.value,
                actor="customer",
                note="Cash on delivery",
            )
        ],
        idempotency_key=idempotency_key,
        placed_at=now,
    )
    await order.insert()
    await cart.delete()

    if idempotency_key:
        await _remember(idempotency_key, user_id, order)

    log.info(
        "order_placed",
        order_id=str(order.id),
        order_number=order.order_number,
        total_paise=order.pricing.total_paise,
        restaurant_id=str(restaurant.id),
    )
    return order


async def list_orders(user_id: str, *, limit: int = 20) -> list[Order]:
    return (
        await Order.find(Order.user_id == user_id)
        .sort(("placed_at", SortDirection.DESCENDING))
        .limit(limit)
        .to_list()
    )


async def get_order(user_id: str, order_id: str) -> Order:
    order = await Order.get(parse_object_id(order_id, what="Order"))
    if order is None or order.user_id != user_id:
        raise NotFoundError("Order not found")
    return order


async def cancel_order(user: User, order_id: str, reason: str | None) -> Order:
    order = await get_order(str(user.id), order_id)
    if order.status != OrderStatus.PLACED:
        raise ConflictError(
            "This order can no longer be cancelled",
            code="INVALID_TRANSITION",
            details={"status": order.status.value},
        )

    now = utc_now()
    order.status = OrderStatus.CANCELLED
    order.cancel_reason = reason
    order.cancelled_at = now
    order.timeline = [
        *order.timeline,
        TimelineEntry(at=now, event=OrderStatus.CANCELLED.value, actor="customer", note=reason),
    ]
    order.updated_at = now
    await order.save()
    log.info("order_cancelled", order_id=str(order.id), reason=reason)
    return order


def to_out(order: Order) -> dict[str, object]:
    return {
        "id": str(order.id),
        "order_number": order.order_number,
        "status": order.status,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": order.restaurant_name,
        "items": order.items,
        "pricing": order.pricing,
        "address": order.address,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "eta_minutes": order.eta_minutes,
        "timeline": order.timeline,
        "notes": order.notes,
        "cancel_reason": order.cancel_reason,
        "reject_reason": order.reject_reason,
        "rider_id": order.rider_id,
        "rider_name": order.rider_name,
        "delivery_status": order.delivery_status,
        "delivery_otp": order.delivery_otp if order.status == OrderStatus.DISPATCHED else None,
        "placed_at": order.placed_at,
    }
