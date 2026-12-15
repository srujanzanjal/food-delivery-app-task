"""Cart routes. Identity comes from the device, not from a login."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.config import Settings, get_settings
from app.modules.cart import service
from app.modules.cart.schemas import AddItemIn, CartOut, ClearOut, QuoteOut, UpdateItemIn

router = APIRouter(prefix="/cart", tags=["cart"])


def owner(request: Request) -> str:
    return service.device_owner_id(request)


Owner = Annotated[str, Depends(owner)]
Config = Annotated[Settings, Depends(get_settings)]


@router.get("", response_model=CartOut, summary="The current cart and its quote")
async def read_cart(
    owner_id: Owner,
    settings: Config,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
) -> CartOut:
    cart = await service.require_cart(owner_id)
    return await service.build_view(cart, latitude=lat, longitude=lng, settings=settings)


@router.get("/quote", response_model=QuoteOut, summary="Price the cart for a delivery point")
async def quote(
    owner_id: Owner,
    settings: Config,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
) -> QuoteOut:
    cart = await service.require_cart(owner_id)
    view = await service.build_view(cart, latitude=lat, longitude=lng, settings=settings)
    return view.quote


@router.post(
    "/items",
    response_model=CartOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a dish, with its options",
)
async def add_item(
    payload: AddItemIn,
    owner_id: Owner,
    settings: Config,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
) -> CartOut:
    cart = await service.add_item(owner_id, payload, settings)
    return await service.build_view(cart, latitude=lat, longitude=lng, settings=settings)


@router.patch("/items/{line_id}", response_model=CartOut, summary="Change quantity, 0 removes")
async def update_item(
    line_id: str,
    payload: UpdateItemIn,
    owner_id: Owner,
    settings: Config,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
) -> CartOut:
    cart = await service.update_line(owner_id, line_id, payload.quantity)
    return await service.build_view(cart, latitude=lat, longitude=lng, settings=settings)


@router.delete("", response_model=ClearOut, summary="Empty the cart")
async def clear_cart(owner_id: Owner) -> ClearOut:
    return ClearOut(cleared=await service.clear(owner_id))
