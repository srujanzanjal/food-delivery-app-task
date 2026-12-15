"""Cart request and response models."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.core.pricing import PricingBreakdown
from app.modules.cart.models import CartItem


class OptionIn(BaseModel):
    group: str = Field(min_length=1, max_length=60)
    choice: str = Field(min_length=1, max_length=60)


class AddItemIn(BaseModel):
    menu_item_id: str
    quantity: int = Field(default=1, ge=1, le=20)
    options: list[OptionIn] = Field(default_factory=list, max_length=10)


class UpdateItemIn(BaseModel):
    quantity: int = Field(ge=0, le=20, description="0 removes the line")


class QuoteOut(BaseModel):
    restaurant_id: str
    restaurant_name: str
    item_count: int
    breakdown: PricingBreakdown


class CartOut(BaseModel):
    cart_id: str
    restaurant_id: str
    restaurant_name: str
    restaurant_slug: str
    restaurant_is_open: bool
    items: list[CartItem] = Field(default_factory=list)
    item_count: int = 0
    quote: QuoteOut


class ClearOut(BaseModel):
    cleared: bool
