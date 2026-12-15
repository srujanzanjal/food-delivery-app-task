"""Rider routes: go online, see offers, claim one, move it, hand it over."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.modules.auth.deps import require_roles
from app.modules.fulfilment import service
from app.modules.fulfilment.models import Delivery, DeliveryStatus, Rider
from app.modules.fulfilment.schemas import (
    AvailabilityIn,
    CompleteIn,
    DeliveryActionOut,
    DeliveryStatusIn,
    EarningsOut,
    OfferListOut,
    OfferOut,
    RiderOut,
)
from app.modules.orders.models import Order
from app.modules.users.models import User, UserRole

router = APIRouter(prefix="/rider", tags=["rider"])

RiderUser = Annotated[User, Depends(require_roles(UserRole.RIDER))]
Config = Annotated[Settings, Depends(get_settings)]


async def current_rider(user: RiderUser) -> Rider:
    return await service.rider_for_user(user)


RiderDep = Annotated[Rider, Depends(current_rider)]

STATUS_FOR = {
    "at_store": DeliveryStatus.AT_STORE,
    "picked_up": DeliveryStatus.PICKED_UP,
    "reached_customer": DeliveryStatus.REACHED_CUSTOMER,
}


def _offer_out(delivery: Delivery, order: Order) -> OfferOut:
    collect = order.pricing.total_paise if order.payment_method.value == "cod" else 0
    return OfferOut(
        delivery_id=str(delivery.id),
        order_id=str(order.id),
        order_number=order.order_number,
        restaurant_name=delivery.restaurant_name,
        restaurant_address=order.address.city,
        drop_address=f"{order.address.line1}, {order.address.city} {order.address.pincode}",
        item_count=sum(item.quantity for item in order.items),
        collect_paise=collect,
        distance_km=delivery.distance_km,
        rider_fee_paise=delivery.rider_fee_paise,
        expires_at=delivery.offer_expires_at,
    )


@router.get("/me", response_model=RiderOut, summary="Your rider profile and cash")
async def me(rider: RiderDep) -> RiderOut:
    return RiderOut(**service.rider_summary(rider))


@router.post("/availability", response_model=RiderOut, summary="Go online or offline")
async def availability(payload: AvailabilityIn, rider: RiderDep) -> RiderOut:
    updated = await service.set_availability(
        rider,
        online=payload.online,
        latitude=payload.latitude,
        longitude=payload.longitude,
    )
    return RiderOut(**service.rider_summary(updated))


@router.get("/offers", response_model=OfferListOut, summary="Open offers and your active runs")
async def offers(rider: RiderDep, settings: Config) -> OfferListOut:
    open_offers = await service.rider_offers(rider, settings)
    active = await service.active_deliveries(rider)

    def build(deliveries: list[Delivery], orders: dict[str, Order]) -> list[OfferOut]:
        rows: list[OfferOut] = []
        for delivery in deliveries:
            order = orders.get(delivery.order_id)
            if order is not None:
                rows.append(_offer_out(delivery, order))
        return rows

    offer_orders = {}
    for delivery in open_offers:
        offer_orders[delivery.order_id] = await service.get_order(delivery.order_id)

    active_orders = {}
    for delivery in active:
        active_orders[delivery.order_id] = await service.get_order(delivery.order_id)

    return OfferListOut(
        offers=build(open_offers, offer_orders), active=build(active, active_orders)
    )


@router.post(
    "/offers/{delivery_id}/accept",
    response_model=DeliveryActionOut,
    summary="Claim a delivery",
)
async def accept(delivery_id: str, rider: RiderDep) -> DeliveryActionOut:
    delivery, order = await service.accept_delivery(rider, delivery_id)
    return DeliveryActionOut(
        delivery_id=str(delivery.id),
        order_id=str(order.id),
        order_number=order.order_number,
        delivery_status=delivery.status.value,
        order_status=order.status.value,
    )


@router.post(
    "/deliveries/{delivery_id}/status",
    response_model=DeliveryActionOut,
    summary="At the store, picked up, or at the door",
)
async def set_status(
    delivery_id: str, payload: DeliveryStatusIn, rider: RiderDep
) -> DeliveryActionOut:
    delivery, order = await service.advance_delivery(rider, delivery_id, STATUS_FOR[payload.status])
    return DeliveryActionOut(
        delivery_id=str(delivery.id),
        order_id=str(order.id),
        order_number=order.order_number,
        delivery_status=delivery.status.value,
        order_status=order.status.value,
    )


@router.post(
    "/deliveries/{delivery_id}/complete",
    response_model=DeliveryActionOut,
    summary="Complete with the customer's door code",
)
async def complete(delivery_id: str, payload: CompleteIn, rider: RiderDep) -> DeliveryActionOut:
    delivery, order = await service.complete_delivery(rider, delivery_id, otp=payload.otp)
    return DeliveryActionOut(
        delivery_id=str(delivery.id),
        order_id=str(order.id),
        order_number=order.order_number,
        delivery_status=delivery.status.value,
        order_status=order.status.value,
    )


@router.get("/earnings", response_model=EarningsOut, summary="Completed runs and cash in hand")
async def earnings(rider: RiderDep) -> EarningsOut:
    return EarningsOut(
        deliveries_completed=rider.deliveries_completed,
        cash_in_hand_paise=rider.cash_in_hand_paise,
    )
