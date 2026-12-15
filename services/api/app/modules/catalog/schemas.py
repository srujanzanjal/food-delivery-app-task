"""Catalogue request and response models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.modules.catalog.models import AddressLine, OptionGroup


class ZoneOut(BaseModel):
    id: str
    city: str
    name: str
    center_latitude: float
    center_longitude: float
    base_delivery_fee_paise: int
    per_km_fee_paise: int
    max_delivery_radius_km: float
    active: bool = True


class ServiceabilityOut(BaseModel):
    serviceable: bool
    zone: ZoneOut | None = None
    eta_min: int | None = None
    delivery_fee_paise: int | None = None
    restaurant_count: int = 0
    message: str | None = None


class RestaurantCard(BaseModel):
    id: str
    name: str
    slug: str
    cuisines: list[str]
    description: str | None = None
    veg_only: bool
    rating_avg: float
    rating_count: int
    prep_time_min: int
    min_order_paise: int
    packaging_fee_paise: int = 0
    image_key: str | None = None
    is_open: bool
    opens_at: str
    closes_at: str
    distance_km: float | None = None
    eta_min: int | None = None
    delivery_fee_paise: int | None = None


class FeedOut(BaseModel):
    serviceable: bool
    zone: ZoneOut | None = None
    restaurants: list[RestaurantCard] = Field(default_factory=list)
    count: int = 0
    total_count: int = 0
    message: str | None = None


class MenuItemOut(BaseModel):
    id: str
    category_id: str
    name: str
    description: str | None = None
    price_paise: int
    veg: bool
    image_key: str | None = None
    available: bool
    option_groups: list[OptionGroup] = Field(default_factory=list)


class MenuCategoryOut(BaseModel):
    id: str
    name: str
    items: list[MenuItemOut] = Field(default_factory=list)


class RestaurantDetailOut(BaseModel):
    restaurant: RestaurantCard
    address: AddressLine
    categories: list[MenuCategoryOut] = Field(default_factory=list)
    item_count: int = 0


class DishHit(BaseModel):
    id: str
    name: str
    price_paise: int
    veg: bool
    available: bool
    restaurant_id: str
    restaurant_name: str
    restaurant_slug: str


class SearchOut(BaseModel):
    query: str
    restaurants: list[RestaurantCard] = Field(default_factory=list)
    dishes: list[DishHit] = Field(default_factory=list)


SortKey = Literal["distance", "rating", "eta"]
