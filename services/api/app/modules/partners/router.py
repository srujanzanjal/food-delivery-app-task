"""Vendor console routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.modules.auth.deps import CurrentUser, require_roles
from app.modules.catalog.models import Restaurant
from app.modules.catalog.schemas import MenuItemOut
from app.modules.partners import service
from app.modules.partners.schemas import (
    ApplicationOut,
    AvailabilityIn,
    CategoryIn,
    CategoryOut,
    MenuItemIn,
    MenuItemPatch,
    PartnerMenuOut,
    RestaurantApplicationIn,
    RestaurantProfileIn,
)
from app.modules.users.models import User, UserRole

router = APIRouter(prefix="/partner", tags=["partner"])

PartnerUser = Annotated[User, Depends(require_roles(UserRole.PARTNER))]

MENU_UNLOCKED = "Your menu unlocks once the application is approved"


async def current_restaurant(user: PartnerUser) -> Restaurant:
    return await service.require_restaurant(user)


OwnRestaurant = Annotated[Restaurant, Depends(current_restaurant)]


@router.post(
    "/applications",
    response_model=ApplicationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Apply to list a restaurant",
)
async def apply(payload: RestaurantApplicationIn, user: CurrentUser) -> ApplicationOut:
    restaurant = await service.apply(user, payload)
    return service.application_out(restaurant)


@router.get("/application", response_model=ApplicationOut, summary="Your application and status")
async def read_application(user: CurrentUser) -> ApplicationOut:
    restaurant = await service.require_restaurant(user)
    return service.application_out(restaurant)


@router.patch("/restaurant", response_model=ApplicationOut, summary="Edit your shop")
async def update_restaurant(
    payload: RestaurantProfileIn, restaurant: OwnRestaurant
) -> ApplicationOut:
    updated = await service.update_profile(restaurant, payload)
    return service.application_out(updated)


@router.patch(
    "/availability",
    response_model=ApplicationOut,
    summary="Pause or resume orders without changing your hours",
)
async def set_availability(payload: AvailabilityIn, restaurant: OwnRestaurant) -> ApplicationOut:
    updated = await service.set_availability(restaurant, payload.is_open_override)
    return service.application_out(updated)


@router.get("/menu", response_model=PartnerMenuOut, summary="Your full menu")
async def read_menu(restaurant: OwnRestaurant) -> PartnerMenuOut:
    return await service.menu(restaurant)


@router.post(
    "/menu/categories",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a menu section",
)
async def create_category(payload: CategoryIn, restaurant: OwnRestaurant) -> CategoryOut:
    category = await service.create_category(restaurant, payload)
    return CategoryOut(
        id=str(category.id),
        name=category.name,
        sort_order=category.sort_order,
        active=category.active,
    )


@router.patch("/menu/categories/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: str, payload: CategoryIn, restaurant: OwnRestaurant
) -> CategoryOut:
    category = await service.update_category(restaurant, category_id, payload)
    return CategoryOut(
        id=str(category.id),
        name=category.name,
        sort_order=category.sort_order,
        active=category.active,
    )


@router.delete("/menu/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(category_id: str, restaurant: OwnRestaurant) -> None:
    await service.delete_category(restaurant, category_id)


@router.post(
    "/menu/items",
    response_model=MenuItemOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a dish",
)
async def create_item(payload: MenuItemIn, restaurant: OwnRestaurant) -> MenuItemOut:
    item = await service.create_item(restaurant, payload)
    return MenuItemOut(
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


@router.patch("/menu/items/{item_id}", response_model=MenuItemOut)
async def update_item(
    item_id: str, payload: MenuItemPatch, restaurant: OwnRestaurant
) -> MenuItemOut:
    item = await service.update_item(restaurant, item_id, payload)
    return MenuItemOut(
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


@router.delete("/menu/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(item_id: str, restaurant: OwnRestaurant) -> None:
    await service.delete_item(restaurant, item_id)
