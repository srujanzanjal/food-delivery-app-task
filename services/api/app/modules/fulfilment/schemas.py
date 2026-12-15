"""Fulfilment request and response models."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AcceptIn(BaseModel):
    prep_time_min: int | None = Field(default=None, ge=5, le=120)


class RejectIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


class AvailabilityIn(BaseModel):
    online: bool
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class RiderOut(BaseModel):
    rider_id: str
    name: str | None = None
    status: str
    deliveries_completed: int
    cash_in_hand_paise: int
    rating_avg: float
    location: dict[str, float] | None = None


class OfferOut(BaseModel):
    delivery_id: str
    order_id: str
    order_number: str
    restaurant_name: str
    restaurant_address: str
    drop_address: str
    item_count: int
    collect_paise: int
    distance_km: float
    rider_fee_paise: int
    expires_at: datetime | None = None


class OfferListOut(BaseModel):
    offers: list[OfferOut]
    active: list[OfferOut]


class DeliveryStatusIn(BaseModel):
    status: Literal["at_store", "picked_up", "reached_customer"]


class CompleteIn(BaseModel):
    otp: str = Field(min_length=4, max_length=6)


class DeliveryActionOut(BaseModel):
    delivery_id: str
    order_id: str
    order_number: str
    delivery_status: str
    order_status: str


class EarningsOut(BaseModel):
    deliveries_completed: int
    cash_in_hand_paise: int
