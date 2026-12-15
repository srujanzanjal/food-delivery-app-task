"""Liveness and readiness. Readiness is the one that gates traffic."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.db import client as db

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", summary="Liveness: the process is up")
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", summary="Readiness: Mongo answers, so traffic can be served")
async def readiness(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, object]:
    mongo_ok = await db.ping()
    redis_state = "not_configured" if not settings.redis_url else "configured"
    if not mongo_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "degraded", "checks": {"mongo": "down", "redis": redis_state}}
    return {"status": "ok", "checks": {"mongo": "ok", "redis": redis_state}}
