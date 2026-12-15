"""The restaurant's live order board."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.config import Settings, get_settings
from app.modules.auth.deps import require_roles
from app.modules.catalog.models import Restaurant
from app.modules.fulfilment import service
from app.modules.fulfilment.schemas import AcceptIn, RejectIn
from app.modules.orders.schemas import OrderListOut, OrderOut
from app.modules.orders.service import to_out
from app.modules.partners import service as partner_service
from app.modules.users.models import User, UserRole

router = APIRouter(prefix="/partner/orders", tags=["partner"])

PartnerUser = Annotated[User, Depends(require_roles(UserRole.PARTNER))]
Config = Annotated[Settings, Depends(get_settings)]


async def current_restaurant(user: PartnerUser) -> Restaurant:
    return await partner_service.require_restaurant(user)


OwnRestaurant = Annotated[Restaurant, Depends(current_restaurant)]


async def _own_order(restaurant: Restaurant, order_id: str):  # noqa: ANN202 - Order
    order = await service.get_order(order_id)
    if order.restaurant_id != str(restaurant.id):
        from app.core.errors import NotFoundError

        raise NotFoundError("Order not found")
    return order


@router.get("", response_model=OrderListOut, summary="Orders for this kitchen")
async def list_orders(
    restaurant: OwnRestaurant,
    statuses: Annotated[
        str | None, Query(alias="status", description="Comma separated, e.g. placed,accepted")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> OrderListOut:
    parsed = [part.strip() for part in statuses.split(",")] if statuses else None
    orders = await service.restaurant_orders(str(restaurant.id), statuses=parsed, limit=limit)
    return OrderListOut(orders=[OrderOut(**to_out(order)) for order in orders], count=len(orders))


@router.post("/{order_id}/accept", response_model=OrderOut, summary="Accept a new order")
async def accept(
    order_id: str,
    payload: AcceptIn,
    restaurant: OwnRestaurant,
    settings: Config,
) -> OrderOut:
    order = await _own_order(restaurant, order_id)
    updated = await service.accept_order(
        order, prep_time_min=payload.prep_time_min, settings=settings
    )
    return OrderOut(**to_out(updated))


@router.post("/{order_id}/reject", response_model=OrderOut, summary="Reject with a reason")
async def reject(order_id: str, payload: RejectIn, restaurant: OwnRestaurant) -> OrderOut:
    order = await _own_order(restaurant, order_id)
    return OrderOut(**to_out(await service.reject_order(order, payload.reason)))


@router.post("/{order_id}/preparing", response_model=OrderOut, summary="Kitchen started")
async def preparing(order_id: str, restaurant: OwnRestaurant) -> OrderOut:
    order = await _own_order(restaurant, order_id)
    return OrderOut(**to_out(await service.mark_preparing(order)))


@router.post("/{order_id}/ready", response_model=OrderOut, summary="Packed and waiting")
async def ready(order_id: str, restaurant: OwnRestaurant, settings: Config) -> OrderOut:
    order = await _own_order(restaurant, order_id)
    return OrderOut(**to_out(await service.mark_ready(order, settings)))


@router.get("/{order_id}", response_model=OrderOut, status_code=status.HTTP_200_OK)
async def read_order(order_id: str, restaurant: OwnRestaurant) -> OrderOut:
    return OrderOut(**to_out(await _own_order(restaurant, order_id)))
