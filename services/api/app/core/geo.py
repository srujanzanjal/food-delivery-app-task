"""Geo helpers.

Straight-line distance with a road factor. That is honest for a first release:
a Distance Matrix call replaces `road_distance_km` later without touching the
pricing or ETA call sites.
"""

from __future__ import annotations

import math
from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

IST = ZoneInfo("Asia/Kolkata")

EARTH_RADIUS_KM = 6371.0088
ROAD_FACTOR = 1.3
AVERAGE_SPEED_KMH = 20.0


class GeoPoint(BaseModel):
    """GeoJSON point. Coordinates are [longitude, latitude], as Mongo expects."""

    type: str = "Point"
    coordinates: list[float] = Field(min_length=2, max_length=2)

    @classmethod
    def from_lat_lng(cls, latitude: float, longitude: float) -> GeoPoint:
        return cls(coordinates=[longitude, latitude])

    @property
    def latitude(self) -> float:
        return self.coordinates[1]

    @property
    def longitude(self) -> float:
        return self.coordinates[0]

    def as_geojson(self) -> dict[str, object]:
        return {"type": "Point", "coordinates": self.coordinates}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return round(2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a)), 2)


def road_distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    return round(haversine_km(lat1, lng1, lat2, lng2) * ROAD_FACTOR, 2)


def travel_minutes(distance_km: float) -> int:
    return int(math.ceil((distance_km / AVERAGE_SPEED_KMH) * 60)) + 4


def eta_minutes(distance_km: float, prep_time_min: int) -> int:
    """Prep and travel overlap, so take the larger plus a handover allowance."""
    return max(prep_time_min, travel_minutes(distance_km)) + 5


def parse_hhmm(value: str) -> int:
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def now_ist() -> datetime:
    return datetime.now(IST)


def is_open_at(
    *,
    opens_at: str,
    closes_at: str,
    open_days: list[int],
    at: datetime | None = None,
) -> bool:
    """Handles a kitchen that closes after midnight, where close is before open."""
    moment = (at or now_ist()).astimezone(IST)
    if moment.weekday() not in open_days:
        return False
    open_min = parse_hhmm(opens_at)
    close_min = parse_hhmm(closes_at)
    current = moment.hour * 60 + moment.minute
    if open_min <= close_min:
        return open_min <= current < close_min
    return current >= open_min or current < close_min
