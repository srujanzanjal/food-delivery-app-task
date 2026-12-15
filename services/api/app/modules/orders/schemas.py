"""Order request and response models."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.orders.models import (
    OrderAddress,
    OrderItem,
    OrderPricing,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    TimelineEntry,
)


class PlaceOrderIn(BaseModel):
    address_id: str
    payment_method: Literal["cod"] = Field(
        default="cod", description="Cash on delivery is the only method in this milestone"
    )
    notes: str | None = Field(default=None, max_length=200)


class CancelOrderIn(BaseModel):
    reason: str | None = Field(default=None, max_length=200)


class OrderOut(BaseModel):
    id: str
    order_number: str
    status: OrderStatus
    restaurant_id: str
    restaurant_name: str
    items: list[OrderItem]
    pricing: OrderPricing
    address: OrderAddress
    payment_method: PaymentMethod
    payment_status: PaymentStatus
    eta_minutes: int | None = None
    timeline: list[TimelineEntry]
    notes: str | None = None
    cancel_reason: str | None = None
    reject_reason: str | None = None
    rider_id: str | None = None
    rider_name: str | None = None
    delivery_status: str = "unassigned"
    delivery_otp: str | None = None
    placed_at: datetime


class OrderListOut(BaseModel):
    orders: list[OrderOut]
    count: int
