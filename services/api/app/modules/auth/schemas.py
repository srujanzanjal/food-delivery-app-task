"""Request and response models for authentication.

The wire contract uses snake_case field names like `refresh_token`. Internally
the fields carry shorter names with aliases, so the JSON stays stable no matter
how the Python side is worded.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.users.models import UserOut


class OtpRequestIn(BaseModel):
    phone: str = Field(min_length=4, max_length=20, examples=["+919876543210"])


class OtpRequestOut(BaseModel):
    phone: str
    expires_in: int
    resend_after: int
    dev_code: str | None = Field(
        default=None,
        description="Only present when DEV_OTP_ECHO is on, i.e. local and test environments.",
    )


class OtpVerifyIn(BaseModel):
    phone: str = Field(min_length=4, max_length=20)
    code: str = Field(min_length=4, max_length=8)
    device: str | None = Field(default=None, max_length=80)


class RefreshIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    token: str = Field(min_length=20, alias="refresh_token")


class LogoutIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    token: str = Field(min_length=20, alias="refresh_token")
    all_devices: bool = False


class TokenPair(BaseModel):
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    access: str = Field(alias="access_token")
    refresh: str = Field(alias="refresh_token")
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class AuthOut(TokenPair):
    user: UserOut


class LogoutOut(BaseModel):
    revoked: int
