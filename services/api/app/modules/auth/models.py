"""OTP and refresh-session documents."""

from __future__ import annotations

from datetime import datetime

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.core.security import utc_now


class OtpRequest(Document):
    phone: str
    code_hash: str
    attempts: int = 0
    consumed: bool = False
    expires_at: datetime
    requested_ip: str | None = None
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "otp_requests"
        indexes = [
            IndexModel([("phone", ASCENDING), ("created_at", DESCENDING)], name="by_phone_recent"),
            IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_expiry"),
        ]


class Session(Document):
    """One refresh token. Rotation issues a new row in the same family."""

    user_id: str
    family_id: str
    refresh_hash: str
    device: str | None = None
    expires_at: datetime
    revoked: bool = False
    revoked_reason: str | None = None
    rotated_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "sessions"
        indexes = [
            IndexModel([("refresh_hash", ASCENDING)], unique=True, name="uniq_refresh"),
            IndexModel([("user_id", ASCENDING)], name="by_user"),
            IndexModel([("family_id", ASCENDING)], name="by_family"),
            IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_expiry"),
        ]
