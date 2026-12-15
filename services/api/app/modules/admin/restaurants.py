"""Admin routes for vendors and zones."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.core.errors import AppError
from app.core.geo import GeoPoint
from app.db.ids import parse_object_id
from app.modules.admin import service as admin_service
from app.modules.auth.deps import require_roles
from app.modules.catalog.models import ServiceabilityZone
from app.modules.catalog.schemas import ZoneOut
from app.modules.catalog.service import zone_out
from app.modules.users.models import User, UserRole

router = APIRouter(prefix="/restaurants", tags=["admin"], dependencies=[])

AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]


class ApproveIn(BaseModel):
    zone_id: str | None = None
    commission_pct: float | None = Field(default=None, ge=0, le=40)


class RejectIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class RestaurantPatchIn(BaseModel):
    zone_id: str | None = None
    commission_pct: float | None = Field(default=None, ge=0, le=40)
    pause: bool | None = None


@router.get("", summary="Applications and live vendors")
async def list_restaurants(
    _: AdminUser,
    status: Annotated[
        str | None, Query(description="applied, approved, live, paused, rejected")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[dict[str, Any]]:
    return await admin_service.list_restaurants(status, limit)


@router.post("/{restaurant_id}/approve", summary="Approve an application")
async def approve(restaurant_id: str, payload: ApproveIn, _: AdminUser) -> dict[str, Any]:
    restaurant = await admin_service.approve(
        restaurant_id, zone_id=payload.zone_id, commission_pct=payload.commission_pct
    )
    return {"id": str(restaurant.id), "status": restaurant.status.value}


@router.post("/{restaurant_id}/reject", summary="Reject an application")
async def reject(restaurant_id: str, payload: RejectIn, _: AdminUser) -> dict[str, Any]:
    restaurant = await admin_service.reject(restaurant_id, payload.reason)
    return {"id": str(restaurant.id), "status": restaurant.status.value}


@router.post("/{restaurant_id}/publish", summary="Make a vendor live")
async def publish(restaurant_id: str, _: AdminUser) -> dict[str, Any]:
    restaurant = await admin_service.publish(restaurant_id)
    return {"id": str(restaurant.id), "status": restaurant.status.value}


@router.patch("/{restaurant_id}", summary="Zone, commission or pause")
async def patch_restaurant(
    restaurant_id: str, payload: RestaurantPatchIn, _: AdminUser
) -> dict[str, Any]:
    restaurant = await admin_service.patch(
        restaurant_id,
        zone_id=payload.zone_id,
        commission_pct=payload.commission_pct,
        pause=payload.pause,
    )
    return {
        "id": str(restaurant.id),
        "status": restaurant.status.value,
        "zone_id": restaurant.zone_id,
        "commission_pct": restaurant.commission_pct,
    }


class ZoneIn(BaseModel):
    city: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=2, max_length=80)
    boundary_points: list[list[float]] = Field(
        min_length=3, description="Polygon ring as [longitude, latitude] pairs"
    )
    center_latitude: float = Field(ge=-90, le=90)
    center_longitude: float = Field(ge=-180, le=180)
    base_delivery_fee_paise: int = Field(default=2500, ge=0, le=20000)
    per_km_fee_paise: int = Field(default=700, ge=0, le=5000)
    max_delivery_radius_km: float = Field(default=8.0, gt=0, le=50)


class ZonePatchIn(BaseModel):
    active: bool | None = None
    base_delivery_fee_paise: int | None = Field(default=None, ge=0, le=20000)
    per_km_fee_paise: int | None = Field(default=None, ge=0, le=5000)
    max_delivery_radius_km: float | None = Field(default=None, gt=0, le=50)


def _polygon(points: list[list[float]]) -> dict[str, Any]:
    ring: list[list[float]] = []
    for point in points:
        if len(point) != 2:
            raise AppError(
                "Each boundary point is [longitude, latitude]",
                code="INVALID_BOUNDARY",
                status_code=422,
            )
        lng, lat = float(point[0]), float(point[1])
        if not (-180 <= lng <= 180 and -90 <= lat <= 90):
            raise AppError("Boundary point out of range", code="INVALID_BOUNDARY", status_code=422)
        ring.append([lng, lat])
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    return {"type": "Polygon", "coordinates": [ring]}


zones_router = APIRouter(prefix="/zones", tags=["admin"])


@zones_router.post("", response_model=ZoneOut, status_code=201, summary="Create a zone")
async def create_zone(payload: ZoneIn, _: AdminUser) -> ZoneOut:
    zone = ServiceabilityZone(
        city=payload.city,
        name=payload.name,
        boundary=_polygon(payload.boundary_points),
        center=GeoPoint.from_lat_lng(payload.center_latitude, payload.center_longitude),
        base_delivery_fee_paise=payload.base_delivery_fee_paise,
        per_km_fee_paise=payload.per_km_fee_paise,
        max_delivery_radius_km=payload.max_delivery_radius_km,
    )
    await zone.insert()
    return zone_out(zone)


@zones_router.get("", response_model=list[ZoneOut], summary="All zones")
async def list_zones(_: AdminUser) -> list[ZoneOut]:
    zones = await ServiceabilityZone.find().to_list()
    return [zone_out(zone) for zone in zones]


@zones_router.patch("/{zone_id}", response_model=ZoneOut, summary="Fees, radius or pause")
async def patch_zone(zone_id: str, payload: ZonePatchIn, _: AdminUser) -> ZoneOut:
    zone = await ServiceabilityZone.get(parse_object_id(zone_id, what="Zone"))
    if zone is None:
        from app.core.errors import NotFoundError

        raise NotFoundError("Zone not found")

    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in updates.items():
        setattr(zone, field, value)
    await zone.save()
    return zone_out(zone)
