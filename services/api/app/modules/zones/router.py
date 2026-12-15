"""Serviceability: can we deliver to this point, and on what terms."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.modules.catalog import service
from app.modules.catalog.schemas import ServiceabilityOut, ZoneOut

router = APIRouter(prefix="/serviceability", tags=["serviceability"])


@router.get("/check", response_model=ServiceabilityOut, summary="Check a delivery point")
async def check(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lng: Annotated[float, Query(ge=-180, le=180)],
) -> ServiceabilityOut:
    return await service.check_serviceability(lat, lng)


@router.get("/zones", response_model=list[ZoneOut], summary="Active zones, for a location picker")
async def zones() -> list[ZoneOut]:
    return await service.list_active_zones()
