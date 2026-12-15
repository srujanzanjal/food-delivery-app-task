"""Riders and deliveries.

A delivery is separate from an order on purpose: a rider can drop out, be
reassigned, or fail to arrive, and none of that should rewrite the order.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from app.core.geo import GeoPoint
from app.core.security import utc_now


class RiderStatus(StrEnum):
    OFFLINE = "offline"
    AVAILABLE = "available"
    ON_DELIVERY = "on_delivery"


class DeliveryStatus(StrEnum):
    UNASSIGNED = "unassigned"
    ASSIGNED = "assigned"
    AT_STORE = "at_store"
    PICKED_UP = "picked_up"
    REACHED_CUSTOMER = "reached_customer"
    COMPLETED = "completed"
    FAILED = "failed"


class Rider(Document):
    user_id: str
    name: str | None = None
    vehicle: str = "bike"
    status: RiderStatus = RiderStatus.OFFLINE
    current_location: GeoPoint | None = None
    rating_avg: float = 0.0
    deliveries_completed: int = 0
    cash_in_hand_paise: int = 0
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "riders"
        indexes = [
            IndexModel([("user_id", ASCENDING)], unique=True, name="uniq_user"),
            IndexModel([("status", ASCENDING)], name="by_status"),
        ]


class Delivery(Document):
    order_id: str
    order_number: str
    restaurant_id: str
    restaurant_name: str
    rider_id: str | None = None
    status: DeliveryStatus = DeliveryStatus.UNASSIGNED
    offered_to: list[str] = Field(default_factory=list)
    offer_expires_at: datetime | None = None
    distance_km: float = 0.0
    rider_fee_paise: int = 0
    picked_up_at: datetime | None = None
    delivered_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "deliveries"
        indexes = [
            IndexModel([("order_id", ASCENDING)], unique=True, name="uniq_order"),
            IndexModel([("rider_id", ASCENDING), ("status", ASCENDING)], name="by_rider"),
            IndexModel([("status", ASCENDING)], name="by_status"),
        ]
