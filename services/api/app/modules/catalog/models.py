"""Catalogue documents: serviceability zones, restaurants, menus."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, TEXT, IndexModel

from app.core.geo import GeoPoint
from app.core.security import utc_now


class RestaurantStatus(StrEnum):
    """The vendor lifecycle from the plan: apply, get approved, add a menu, go live."""

    APPLIED = "applied"
    APPROVED = "approved"
    LIVE = "live"
    PAUSED = "paused"
    REJECTED = "rejected"


class AddressLine(BaseModel):
    line1: str
    line2: str | None = None
    city: str
    pincode: str


class ServiceabilityZone(Document):
    city: str
    name: str
    boundary: dict[str, Any]
    center: GeoPoint
    base_delivery_fee_paise: int = 2500
    per_km_fee_paise: int = 700
    max_delivery_radius_km: float = 8.0
    active: bool = True
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "serviceability_zones"
        indexes = [
            IndexModel([("boundary", "2dsphere")], name="geo_boundary"),
            IndexModel([("city", ASCENDING)], name="by_city"),
        ]


class Restaurant(Document):
    name: str
    slug: str
    owner_user_id: str
    cuisines: list[str] = Field(default_factory=list)
    description: str | None = None
    veg_only: bool = False
    location: GeoPoint
    address: AddressLine
    zone_id: str | None = None
    status: RestaurantStatus = RestaurantStatus.APPLIED
    fssai_license: str | None = None
    gstin: str | None = None
    prep_time_min: int = 25
    min_order_paise: int = 0
    packaging_fee_paise: int = 0
    commission_pct: float = 18.0
    rating_avg: float = 0.0
    rating_count: int = 0
    opens_at: str = "10:00"
    closes_at: str = "23:00"
    open_days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])
    is_open_override: bool | None = None
    image_key: str | None = None
    rejection_reason: str | None = None
    approved_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "restaurants"
        indexes = [
            IndexModel([("slug", ASCENDING)], unique=True, name="uniq_slug"),
            IndexModel([("location", "2dsphere")], name="geo_location"),
            IndexModel([("status", ASCENDING), ("zone_id", ASCENDING)], name="by_status_zone"),
            IndexModel([("owner_user_id", ASCENDING)], name="by_owner"),
            IndexModel([("name", TEXT), ("cuisines", TEXT)], name="text_search"),
        ]


class RestaurantStaff(Document):
    restaurant_id: str
    user_id: str
    role: str = "owner"
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "restaurant_staff"
        indexes = [
            IndexModel(
                [("user_id", ASCENDING), ("restaurant_id", ASCENDING)],
                unique=True,
                name="uniq_user_restaurant",
            ),
            IndexModel([("user_id", ASCENDING)], name="by_user"),
            IndexModel([("restaurant_id", ASCENDING)], name="by_restaurant"),
        ]


class MenuCategory(Document):
    restaurant_id: str
    name: str
    sort_order: int = 0
    active: bool = True
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "menu_categories"
        indexes = [
            IndexModel(
                [("restaurant_id", ASCENDING), ("sort_order", ASCENDING)], name="by_restaurant"
            )
        ]


class OptionChoice(BaseModel):
    name: str
    delta_paise: int = 0


class OptionGroup(BaseModel):
    name: str
    min_select: int = 0
    max_select: int = 1
    choices: list[OptionChoice] = Field(default_factory=list)


class MenuItem(Document):
    restaurant_id: str
    category_id: str
    name: str
    description: str | None = None
    price_paise: int
    veg: bool = True
    image_key: str | None = None
    available: bool = True
    option_groups: list[OptionGroup] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    sort_order: int = 0
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "menu_items"
        indexes = [
            IndexModel(
                [("restaurant_id", ASCENDING), ("available", ASCENDING)],
                name="by_restaurant_available",
            ),
            IndexModel(
                [
                    ("restaurant_id", ASCENDING),
                    ("category_id", ASCENDING),
                    ("sort_order", DESCENDING),
                ],
                name="by_category",
            ),
            IndexModel([("name", TEXT), ("description", TEXT)], name="text_search"),
        ]
