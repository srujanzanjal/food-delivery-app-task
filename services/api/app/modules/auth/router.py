"""Auth routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from app.core.config import Settings, get_settings
from app.modules.auth import service
from app.modules.auth.deps import Limiter
from app.modules.auth.schemas import (
    AuthOut,
    LogoutIn,
    LogoutOut,
    OtpRequestIn,
    OtpRequestOut,
    OtpVerifyIn,
    RefreshIn,
    TokenPair,
)
from app.modules.users.models import to_user_out

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/otp/request", response_model=OtpRequestOut, status_code=status.HTTP_202_ACCEPTED)
async def request_otp(
    payload: OtpRequestIn,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    limiter: Limiter,
) -> OtpRequestOut:
    result = await service.request_otp(
        settings,
        payload.phone,
        request.client.host if request.client else None,
        limiter,
    )
    return OtpRequestOut(**result)


@router.post("/otp/verify", response_model=AuthOut)
async def verify_otp(
    payload: OtpVerifyIn,
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthOut:
    user, access, refresh, expires_in = await service.verify_otp_code(
        settings, payload.phone, payload.code, payload.device
    )
    body = {
        "access_token": access,
        "refresh_token": refresh,
        "expires_in": expires_in,
        "user": to_user_out(user),
    }
    return AuthOut(**body)


@router.post("/refresh", response_model=TokenPair)
async def refresh(
    payload: RefreshIn,
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenPair:
    _, access, refresh, expires_in = await service.rotate_session(settings, payload.token)
    body = {"access_token": access, "refresh_token": refresh, "expires_in": expires_in}
    return TokenPair(**body)


@router.post("/logout", response_model=LogoutOut)
async def logout(payload: LogoutIn) -> LogoutOut:
    revoked = await service.revoke(payload.token, all_devices=payload.all_devices)
    return LogoutOut(revoked=revoked)
