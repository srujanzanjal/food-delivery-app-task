"""Order documents.

An order is an immutable snapshot: prices, options and the delivery address are
copied in at placement, so a later menu edit never rewrites history.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.core.security import utc_now
from app.modules.cart.models import ChosenOption


class OrderStatus(StrEnum):
    PLACED = "placed"
    ACCEPTED = "accepted"
    PREPARING = "preparing"
    READY = "ready"
    DISPATCHED = "dispatched"
    DELIVERED = "delivered"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class PaymentMethod(StrEnum):
    COD = "cod"


class PaymentStatus(StrEnum):
    PENDING = "pending"
    CAPTURED = "captured"
    REFUNDED = "refunded"


class OrderItem(BaseModel):
    menu_item_id: str
    name: str
    unit_price_paise: int
    quantity: int
    options: list[ChosenOption] = Field(default_factory=list)
    line_total_paise: int
    veg: bool = True


class OrderAddress(BaseModel):
    label: str
    line1: str
    line2: str | None = None
    city: str
    pincode: str
    latitude: float
    longitude: float
    instructions: str | None = None


class OrderPricing(BaseModel):
    item_total_paise: int
    packaging_paise: int
    delivery_fee_paise: int
    platform_fee_paise: int
    tax_paise: int
    total_paise: int
    distance_km: float


class TimelineEntry(BaseModel):
    at: datetime = Field(default_factory=utc_now)
    event: str
    actor: str = "system"
    note: str | None = None


class Order(Document):
    order_number: str
    user_id: str
    restaurant_id: str
    restaurant_name: str
    status: OrderStatus = OrderStatus.PLACED
    items: list[OrderItem] = Field(default_factory=list)
    pricing: OrderPricing
    address: OrderAddress
    payment_method: PaymentMethod = PaymentMethod.COD
    payment_status: PaymentStatus = PaymentStatus.PENDING
    eta_minutes: int | None = None
    timeline: list[TimelineEntry] = Field(default_factory=list)
    notes: str | None = None
    cancel_reason: str | None = None
    cancelled_at: datetime | None = None
    reject_reason: str | None = None
    rider_id: str | None = None
    rider_name: str | None = None
    delivery_status: str = "unassigned"
    delivery_otp: str = ""
    accepted_at: datetime | None = None
    ready_at: datetime | None = None
    dispatched_at: datetime | None = None
    delivered_at: datetime | None = None
    idempotency_key: str | None = None
    placed_at: datetime = Field(default_factory=utc_now)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "orders"
        indexes = [
            IndexModel([("order_number", ASCENDING)], unique=True, name="uniq_order_number"),
            IndexModel([("user_id", ASCENDING), ("placed_at", DESCENDING)], name="by_user"),
            IndexModel([("restaurant_id", ASCENDING), ("status", ASCENDING)], name="by_restaurant"),
        ]


class Counter(Document):
    """Atomic sequence for readable order numbers."""

    name: str
    value: int = 0

    class Settings:
        name = "counters"
        indexes = [IndexModel([("name", ASCENDING)], unique=True, name="uniq_counter")]


class IdempotencyRecord(Document):
    key: str
    user_id: str
    route: str
    response: dict
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "idempotency_keys"
        indexes = [
            IndexModel(
                [("key", ASCENDING), ("user_id", ASCENDING)], unique=True, name="uniq_key_user"
            )
        ]
