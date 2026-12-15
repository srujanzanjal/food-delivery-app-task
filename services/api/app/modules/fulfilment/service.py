"""Fulfilment rules: the restaurant moves the order, the rider moves the delivery.

Two state machines, one place. Order status answers "how is the food"; delivery
status answers "where is the rider". They change together only at pickup and at
handover, which are the two moments both are true at once.
"""

from __future__ import annotations

from datetime import timedelta

from beanie import SortDirection
from pymongo import ReturnDocument

from app.core.config import Settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.geo import GeoPoint, haversine_km
from app.core.logging import get_logger
from app.core.security import utc_now
from app.db.ids import parse_object_id
from app.modules.catalog.models import Restaurant
from app.modules.fulfilment.models import Delivery, DeliveryStatus, Rider, RiderStatus
from app.modules.orders.models import Order, OrderStatus, PaymentStatus, TimelineEntry
from app.modules.users.models import User

log = get_logger(__name__)

# What an order may become, from where.
ORDER_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PLACED: {OrderStatus.ACCEPTED, OrderStatus.REJECTED, OrderStatus.CANCELLED},
    # A small kitchen may skip an explicit "preparing" tap and go straight to packed.
    OrderStatus.ACCEPTED: {OrderStatus.PREPARING, OrderStatus.READY, OrderStatus.CANCELLED},
    OrderStatus.PREPARING: {OrderStatus.READY},
    OrderStatus.READY: {OrderStatus.DISPATCHED},
    OrderStatus.DISPATCHED: {OrderStatus.DELIVERED},
}


def can_transition(current: OrderStatus, target: OrderStatus) -> bool:
    return target in ORDER_TRANSITIONS.get(current, set())


def transition(order: Order, target: OrderStatus, *, actor: str, note: str | None = None) -> None:
    """The only way an order status changes."""
    if not can_transition(order.status, target):
        raise ConflictError(
            f"An order cannot go from {order.status.value} to {target.value}",
            code="INVALID_TRANSITION",
            details={"from": order.status.value, "to": target.value},
        )
    now = utc_now()
    order.status = target
    order.timeline = [
        *order.timeline,
        TimelineEntry(at=now, event=target.value, actor=actor, note=note),
    ]
    order.updated_at = now
    if target == OrderStatus.ACCEPTED:
        order.accepted_at = now
    elif target == OrderStatus.READY:
        order.ready_at = now
    elif target == OrderStatus.DISPATCHED:
        order.dispatched_at = now
    elif target == OrderStatus.DELIVERED:
        order.delivered_at = now
    elif target == OrderStatus.CANCELLED:
        order.cancelled_at = now


async def get_order(order_id: str) -> Order:
    order = await Order.get(parse_object_id(order_id, what="Order"))
    if order is None:
        raise NotFoundError("Order not found")
    return order


async def restaurant_orders(
    restaurant_id: str, *, statuses: list[str] | None, limit: int
) -> list[Order]:
    allowed = {status.value for status in OrderStatus}
    unknown = [status for status in (statuses or []) if status not in allowed]
    if unknown:
        raise AppError(
            "Unknown order status",
            code="INVALID_STATUS",
            status_code=422,
            details={"unknown": unknown, "allowed": sorted(allowed)},
        )

    query: dict[str, object] = {"restaurant_id": restaurant_id}
    if statuses:
        query["status"] = {"$in": statuses}

    return (
        await Order.find(query).sort(("placed_at", SortDirection.DESCENDING)).limit(limit).to_list()
    )


async def accept_order(order: Order, *, prep_time_min: int | None, settings: Settings) -> Order:
    if order.status != OrderStatus.PLACED:
        raise ConflictError(
            "Only a new order can be accepted",
            code="INVALID_TRANSITION",
            details={"status": order.status.value},
        )
    transition(order, OrderStatus.ACCEPTED, actor="restaurant", note="Order accepted")
    if prep_time_min is not None:
        order.eta_minutes = max(prep_time_min, 5) + 10
    await order.save()
    await open_delivery(order, settings)
    log.info("order_accepted", order_id=str(order.id))
    return order


async def reject_order(order: Order, reason: str) -> Order:
    if order.status != OrderStatus.PLACED:
        raise ConflictError(
            "Only a new order can be rejected",
            code="INVALID_TRANSITION",
            details={"status": order.status.value},
        )
    transition(order, OrderStatus.REJECTED, actor="restaurant", note=reason)
    order.reject_reason = reason
    await order.save()
    log.info("order_rejected", order_id=str(order.id), reason=reason)
    return order


async def mark_preparing(order: Order) -> Order:
    transition(order, OrderStatus.PREPARING, actor="restaurant", note="Kitchen started")
    await order.save()
    return order


async def mark_ready(order: Order, settings: Settings) -> Order:
    transition(order, OrderStatus.READY, actor="restaurant", note="Packed and waiting")
    await order.save()
    await open_delivery(order, settings)
    return order


async def open_delivery(order: Order, settings: Settings) -> Delivery:
    """Create the delivery once, and offer it to nearby riders."""
    existing = await Delivery.find_one(Delivery.order_id == str(order.id))
    if existing is not None:
        return existing

    distance = order.pricing.distance_km
    fee = settings.rider_base_fee_paise + int(distance * settings.rider_per_km_paise)
    delivery = Delivery(
        order_id=str(order.id),
        order_number=order.order_number,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant_name,
        distance_km=distance,
        rider_fee_paise=fee,
    )
    await delivery.insert()
    await offer_delivery(delivery, settings)
    log.info("delivery_opened", delivery_id=str(delivery.id), order_id=str(order.id))
    return delivery


async def offer_delivery(delivery: Delivery, settings: Settings) -> Delivery:
    """Offer to the nearest available riders, with an expiry."""
    restaurant = await Restaurant.get(parse_object_id(delivery.restaurant_id, what="Restaurant"))
    if restaurant is None or not restaurant.zone_id:
        return delivery

    riders = await Rider.find(Rider.status == RiderStatus.AVAILABLE).to_list()
    nearby: list[tuple[float, Rider]] = []
    for rider in riders:
        if rider.current_location is None:
            continue
        distance = haversine_km(
            rider.current_location.latitude,
            rider.current_location.longitude,
            restaurant.location.latitude,
            restaurant.location.longitude,
        )
        if distance <= settings.dispatch_radius_km:
            nearby.append((distance, rider))

    nearby.sort(key=lambda pair: pair[0])
    offered = [str(rider.id) for _, rider in nearby[:3]]
    if not offered:
        return delivery

    delivery.offered_to = offered
    delivery.offer_expires_at = utc_now() + timedelta(seconds=settings.offer_ttl_seconds)
    delivery.updated_at = utc_now()
    await delivery.save()
    log.info("delivery_offered", delivery_id=str(delivery.id), riders=len(offered))
    return delivery


async def ensure_offers(rider: Rider, settings: Settings) -> None:
    """Lazy re-dispatch: a rider asking for work revives stale offers near them."""
    if rider.status != RiderStatus.AVAILABLE or rider.current_location is None:
        return

    waiting = await Delivery.find(Delivery.status == DeliveryStatus.UNASSIGNED).to_list()
    for delivery in waiting:
        expired = delivery.offer_expires_at is None or delivery.offer_expires_at <= utc_now()
        already_offered = str(rider.id) in delivery.offered_to and not expired
        if already_offered:
            continue
        restaurant = await Restaurant.get(
            parse_object_id(delivery.restaurant_id, what="Restaurant")
        )
        if restaurant is None:
            continue
        distance = haversine_km(
            rider.current_location.latitude,
            rider.current_location.longitude,
            restaurant.location.latitude,
            restaurant.location.longitude,
        )
        if distance > settings.dispatch_radius_km:
            continue
        delivery.offered_to = [str(rider.id)]
        delivery.offer_expires_at = utc_now() + timedelta(seconds=settings.offer_ttl_seconds)
        delivery.updated_at = utc_now()
        await delivery.save()


async def rider_offers(rider: Rider, settings: Settings) -> list[Delivery]:
    if rider.status != RiderStatus.AVAILABLE:
        return []
    await ensure_offers(rider, settings)

    candidates = await Delivery.find(
        {"status": DeliveryStatus.UNASSIGNED.value, "offered_to": str(rider.id)}
    ).to_list()

    now = utc_now()
    return [
        delivery
        for delivery in candidates
        if delivery.offer_expires_at is not None and delivery.offer_expires_at > now
    ]


async def accept_delivery(rider: Rider, delivery_id: str) -> tuple[Delivery, Order]:
    """Atomic claim: two riders tapping at once must not both get the order."""
    delivery = await Delivery.get(parse_object_id(delivery_id, what="Delivery"))
    if delivery is None:
        raise NotFoundError("Delivery not found")
    if delivery.offer_expires_at is None or delivery.offer_expires_at <= utc_now():
        raise ConflictError("That offer has expired", code="OFFER_EXPIRED")

    claimed = await Delivery.get_pymongo_collection().find_one_and_update(
        {"_id": delivery.id, "status": DeliveryStatus.UNASSIGNED.value, "rider_id": None},
        {
            "$set": {
                "rider_id": str(rider.id),
                "status": DeliveryStatus.ASSIGNED.value,
                "updated_at": utc_now(),
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if claimed is None:
        raise ConflictError("Another rider took this delivery", code="DELIVERY_TAKEN")

    order = await get_order(delivery.order_id)
    if order.status not in {OrderStatus.ACCEPTED, OrderStatus.PREPARING, OrderStatus.READY}:
        raise ConflictError(
            "This order is no longer deliverable",
            code="INVALID_TRANSITION",
            details={"status": order.status.value},
        )

    order.rider_id = str(rider.id)
    order.rider_name = rider.name
    order.delivery_status = DeliveryStatus.ASSIGNED.value
    order.timeline = [
        *order.timeline,
        TimelineEntry(event="rider_assigned", actor="rider", note=rider.name),
    ]
    order.updated_at = utc_now()
    await order.save()

    rider.status = RiderStatus.ON_DELIVERY
    rider.updated_at = utc_now()
    await rider.save()

    refreshed = await Delivery.get(delivery.id)
    assert refreshed is not None
    log.info("delivery_assigned", delivery_id=str(delivery.id), rider_id=str(rider.id))
    return refreshed, order


async def advance_delivery(
    rider: Rider, delivery_id: str, target: DeliveryStatus
) -> tuple[Delivery, Order]:
    delivery = await Delivery.get(parse_object_id(delivery_id, what="Delivery"))
    if delivery is None or delivery.rider_id != str(rider.id):
        raise NotFoundError("Delivery not found")

    order = await get_order(delivery.order_id)

    if target == DeliveryStatus.AT_STORE:
        if delivery.status != DeliveryStatus.ASSIGNED:
            raise ConflictError("Not assigned to this delivery", code="INVALID_TRANSITION")
    elif target == DeliveryStatus.PICKED_UP:
        if delivery.status not in {DeliveryStatus.AT_STORE, DeliveryStatus.ASSIGNED}:
            raise ConflictError("Collect the food before marking pickup", code="INVALID_TRANSITION")
        transition(order, OrderStatus.DISPATCHED, actor="rider", note="Picked up")
    elif target == DeliveryStatus.REACHED_CUSTOMER:
        if delivery.status != DeliveryStatus.PICKED_UP:
            raise ConflictError("Pick up the food first", code="INVALID_TRANSITION")
    else:
        raise AppError("Unsupported delivery status", code="INVALID_STATUS", status_code=422)

    now = utc_now()
    delivery.status = target
    delivery.updated_at = now
    if target == DeliveryStatus.PICKED_UP:
        delivery.picked_up_at = now
    await delivery.save()

    order.delivery_status = target.value
    if target == DeliveryStatus.PICKED_UP:
        order.dispatched_at = now
    order.updated_at = now
    await order.save()
    return delivery, order


async def complete_delivery(rider: Rider, delivery_id: str, *, otp: str) -> tuple[Delivery, Order]:
    """The door OTP is what turns 'I delivered it' into a fact."""
    delivery = await Delivery.get(parse_object_id(delivery_id, what="Delivery"))
    if delivery is None or delivery.rider_id != str(rider.id):
        raise NotFoundError("Delivery not found")
    if delivery.status not in {DeliveryStatus.PICKED_UP, DeliveryStatus.REACHED_CUSTOMER}:
        raise ConflictError("Pick up the food first", code="INVALID_TRANSITION")

    order = await get_order(delivery.order_id)
    if not order.delivery_otp or otp.strip() != order.delivery_otp:
        raise AppError(
            "That delivery code is not right",
            code="DELIVERY_OTP_INVALID",
            status_code=400,
        )

    now = utc_now()
    transition(order, OrderStatus.DELIVERED, actor="rider", note="Handed over")
    order.delivered_at = now
    order.delivery_status = DeliveryStatus.COMPLETED.value
    order.payment_status = PaymentStatus.CAPTURED
    order.updated_at = now
    await order.save()

    delivery.status = DeliveryStatus.COMPLETED
    delivery.delivered_at = now
    delivery.updated_at = now
    await delivery.save()

    rider.status = RiderStatus.AVAILABLE
    rider.deliveries_completed += 1
    if order.payment_method.value == "cod":
        rider.cash_in_hand_paise += order.pricing.total_paise
    rider.updated_at = now
    await rider.save()

    log.info(
        "delivery_completed",
        delivery_id=str(delivery.id),
        order_id=str(order.id),
        cash_paise=order.pricing.total_paise if order.payment_method.value == "cod" else 0,
    )
    return delivery, order


async def active_deliveries(rider: Rider) -> list[Delivery]:
    active = [
        DeliveryStatus.ASSIGNED.value,
        DeliveryStatus.AT_STORE.value,
        DeliveryStatus.PICKED_UP.value,
        DeliveryStatus.REACHED_CUSTOMER.value,
    ]
    return await Delivery.find({"rider_id": str(rider.id), "status": {"$in": active}}).to_list()


def rider_summary(rider: Rider) -> dict[str, object]:
    return {
        "rider_id": str(rider.id),
        "name": rider.name,
        "status": rider.status.value,
        "deliveries_completed": rider.deliveries_completed,
        "cash_in_hand_paise": rider.cash_in_hand_paise,
        "rating_avg": rider.rating_avg,
        "location": (
            {
                "latitude": rider.current_location.latitude,
                "longitude": rider.current_location.longitude,
            }
            if rider.current_location
            else None
        ),
    }


async def set_availability(
    rider: Rider, *, online: bool, latitude: float | None, longitude: float | None
) -> Rider:
    if online:
        if latitude is None or longitude is None:
            raise AppError(
                "Share your location to go online",
                code="LOCATION_REQUIRED",
                status_code=422,
            )
        rider.status = RiderStatus.AVAILABLE
        rider.current_location = GeoPoint.from_lat_lng(latitude, longitude)
    else:
        if rider.status == RiderStatus.ON_DELIVERY:
            raise ConflictError(
                "Finish the delivery before going offline", code="DELIVERY_IN_PROGRESS"
            )
        rider.status = RiderStatus.OFFLINE
    rider.updated_at = utc_now()
    await rider.save()
    return rider


async def rider_for_user(user: User) -> Rider:
    rider = await Rider.find_one(Rider.user_id == str(user.id))
    if rider is None:
        raise NotFoundError("You are not registered as a rider")
    return rider


async def register_rider(*, name: str | None, vehicle: str, user: User) -> Rider:
    existing = await Rider.find_one(Rider.user_id == str(user.id))
    if existing is not None:
        return existing
    rider = Rider(user_id=str(user.id), name=name or user.name, vehicle=vehicle)
    await rider.insert()
    return rider
