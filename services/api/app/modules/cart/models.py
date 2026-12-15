"""Cart documents.

One active cart per device. A cart belongs to exactly one restaurant: the
marketplace model says a delivery is one pickup, so mixing kitchens would make
the fee and the ETA meaningless.
"""

from __future__ import annotations

from datetime import datetime

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import ASCENDING, IndexModel

from app.core.security import utc_now


class ChosenOption(BaseModel):
    group: str
    choice: str
    delta_paise: int = 0


class CartItem(BaseModel):
    line_id: str
    menu_item_id: str
    name: str
    unit_price_paise: int
    quantity: int
    options: list[ChosenOption] = Field(default_factory=list)
    line_total_paise: int
    veg: bool = True
    image_key: str | None = None


class Cart(Document):
    owner_id: str
    restaurant_id: str
    items: list[CartItem] = Field(default_factory=list)
    coupon_code: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "carts"
        indexes = [
            IndexModel([("owner_id", ASCENDING)], unique=True, name="uniq_owner"),
            IndexModel([("updated_at", ASCENDING)], name="by_updated"),
        ]

    def line_signature(self, menu_item_id: str, chosen: list[ChosenOption]) -> str:
        picks = ",".join(sorted(f"{option.group}={option.choice}" for option in chosen))
        return f"{menu_item_id}|{picks}"
