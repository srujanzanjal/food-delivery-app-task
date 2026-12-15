"""Profile and address models."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class ProfileUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    email: str | None = Field(default=None, max_length=120)

    @field_validator("email")
    @classmethod
    def _email_shape(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("must be an email address")
        return value.lower()


class AddressIn(BaseModel):
    label: str = Field(default="Home", min_length=1, max_length=30)
    line1: str = Field(min_length=3, max_length=160)
    line2: str | None = Field(default=None, max_length=160)
    city: str = Field(min_length=2, max_length=60)
    pincode: str = Field(min_length=4, max_length=10)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    instructions: str | None = Field(default=None, max_length=200)


class AddressOut(BaseModel):
    id: str
    label: str
    line1: str
    line2: str | None = None
    city: str
    pincode: str
    latitude: float
    longitude: float
    instructions: str | None = None
