"""Vendor-side models: applying, editing the shop, running the menu."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.modules.catalog.models import AddressLine, OptionGroup
from app.modules.catalog.schemas import MenuCategoryOut, RestaurantCard


class RestaurantApplicationIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    cuisines: list[str] = Field(min_length=1, max_length=5)
    description: str | None = Field(default=None, max_length=400)
    veg_only: bool = False
    line1: str = Field(min_length=3, max_length=160)
    line2: str | None = Field(default=None, max_length=160)
    city: str = Field(min_length=2, max_length=60)
    pincode: str = Field(min_length=4, max_length=10)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    fssai_license: str = Field(min_length=6, max_length=40)
    gstin: str | None = Field(default=None, max_length=20)
    prep_time_min: int = Field(default=25, ge=5, le=240)
    min_order_paise: int = Field(default=0, ge=0, le=500000)


class ApplicationOut(BaseModel):
    restaurant: RestaurantCard
    address: AddressLine
    status: str
    rejection_reason: str | None = None
    can_manage_menu: bool


class RestaurantProfileIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=400)
    cuisines: list[str] | None = Field(default=None, min_length=1, max_length=5)
    prep_time_min: int | None = Field(default=None, ge=5, le=240)
    min_order_paise: int | None = Field(default=None, ge=0, le=500000)
    packaging_fee_paise: int | None = Field(default=None, ge=0, le=100000)
    opens_at: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    closes_at: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    open_days: list[int] | None = Field(default=None, max_length=7)
    image_key: str | None = Field(default=None, max_length=200)


class AvailabilityIn(BaseModel):
    is_open_override: bool | None = None


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    sort_order: int = Field(default=0, ge=0, le=999)


class CategoryOut(BaseModel):
    id: str
    name: str
    sort_order: int
    active: bool


class MenuItemIn(BaseModel):
    category_id: str
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=400)
    price_paise: int = Field(ge=100, le=500000, description="Integer paise, minimum 1 rupee")
    veg: bool = True
    image_key: str | None = Field(default=None, max_length=200)
    available: bool = True
    option_groups: list[OptionGroup] = Field(default_factory=list, max_length=6)
    tags: list[str] = Field(default_factory=list, max_length=8)
    sort_order: int = Field(default=0, ge=0, le=999)


class MenuItemPatch(BaseModel):
    category_id: str | None = None
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=400)
    price_paise: int | None = Field(default=None, ge=100, le=500000)
    veg: bool | None = None
    image_key: str | None = Field(default=None, max_length=200)
    available: bool | None = None
    option_groups: list[OptionGroup] | None = Field(default=None, max_length=6)
    tags: list[str] | None = Field(default=None, max_length=8)
    sort_order: int | None = Field(default=None, ge=0, le=999)


class PartnerMenuOut(BaseModel):
    categories: list[CategoryOut]
    menu: list[MenuCategoryOut]
    available_item_count: int
