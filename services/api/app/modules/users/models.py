"""User and address documents.

One users collection holds every role. A person can be a customer and a rider at
the same time, so roles is an array rather than a column.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from beanie import Document
from pydantic import BaseModel, ConfigDict, Field
from pymongo import ASCENDING, IndexModel

from app.core.geo import GeoPoint
from app.core.security import utc_now


class UserRole(StrEnum):
    CUSTOMER = "customer"
    PARTNER = "partner"
    RIDER = "rider"
    ADMIN = "admin"


class UserStatus(StrEnum):
    ACTIVE = "active"
    BLOCKED = "blocked"
    DELETED = "deleted"


class User(Document):
    phone: str
    name: str | None = None
    email: str | None = None
    roles: list[UserRole] = Field(default_factory=lambda: [UserRole.CUSTOMER])
    status: UserStatus = UserStatus.ACTIVE
    default_address_id: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "users"
        indexes = [
            IndexModel([("phone", ASCENDING)], unique=True, name="uniq_phone"),
            IndexModel([("roles", ASCENDING)], name="by_role"),
        ]

    @property
    def role_values(self) -> list[str]:
        return [role.value for role in self.roles]


class Address(Document):
    user_id: str
    label: str = "Home"
    line1: str
    line2: str | None = None
    city: str
    pincode: str
    location: GeoPoint
    instructions: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    class Settings:
        name = "addresses"
        indexes = [
            IndexModel([("user_id", ASCENDING)], name="by_user"),
            IndexModel([("location", "2dsphere")], name="geo"),
        ]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    phone: str
    name: str | None = None
    email: str | None = None
    roles: list[UserRole]
    status: UserStatus
    created_at: datetime


def to_user_out(user: User) -> UserOut:
    return UserOut(
        id=str(user.id),
        phone=user.phone,
        name=user.name,
        email=user.email,
        roles=user.roles,
        status=user.status,
        created_at=user.created_at,
    )
