"""ObjectId helpers so a malformed id is a 404, never a 500."""

from __future__ import annotations

from beanie import PydanticObjectId

from app.core.errors import NotFoundError


def try_parse_object_id(value: str | None) -> PydanticObjectId | None:
    if not value:
        return None
    try:
        return PydanticObjectId(value)
    except Exception:  # noqa: BLE001 - any bad id is simply not found
        return None


def parse_object_id(value: str | None, *, what: str = "Resource") -> PydanticObjectId:
    parsed = try_parse_object_id(value)
    if parsed is None:
        raise NotFoundError(f"{what} not found")
    return parsed
