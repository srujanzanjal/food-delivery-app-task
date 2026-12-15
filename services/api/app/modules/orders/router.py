"""Order routes. Login is required here, and only here."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, status

from app.core.config import Settings, get_settings
from app.modules.auth.deps import CurrentUser
from app.modules.cart.router import Owner
from app.modules.orders import service
from app.modules.orders.schemas import (
    CancelOrderIn,
    OrderListOut,
    OrderOut,
    PlaceOrderIn,
)

router = APIRouter(prefix="/orders", tags=["orders"])

Config = Annotated[Settings, Depends(get_settings)]


@router.post(
    "",
    response_model=OrderOut,
    status_code=status.HTTP_201_CREATED,
    summary="Place a cash-on-delivery order from the current cart",
)
async def place_order(
    payload: PlaceOrderIn,
    user: CurrentUser,
    device_id: Owner,
    settings: Config,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=80)] = None,
) -> OrderOut:
    order = await service.place_order(
        user,
        payload=payload,
        device_id=device_id,
        settings=settings,
        idempotency_key=idempotency_key,
    )
    return OrderOut(**service.to_out(order))


@router.get("", response_model=OrderListOut, summary="Your orders, newest first")
async def list_orders(
    user: CurrentUser, limit: Annotated[int, Query(ge=1, le=50)] = 20
) -> OrderListOut:
    orders = await service.list_orders(str(user.id), limit=limit)
    return OrderListOut(
        orders=[OrderOut(**service.to_out(order)) for order in orders], count=len(orders)
    )


@router.get("/{order_id}", response_model=OrderOut, summary="One order and its timeline")
async def read_order(order_id: str, user: CurrentUser) -> OrderOut:
    return OrderOut(**service.to_out(await service.get_order(str(user.id), order_id)))


@router.post("/{order_id}/cancel", response_model=OrderOut, summary="Cancel before pickup")
async def cancel_order(order_id: str, payload: CancelOrderIn, user: CurrentUser) -> OrderOut:
    order = await service.cancel_order(user, order_id, payload.reason)
    return OrderOut(**service.to_out(order))
