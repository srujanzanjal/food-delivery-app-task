"""Admin: put a rider on the roster."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.modules.auth.deps import require_roles
from app.modules.auth.service import normalize_phone
from app.modules.fulfilment import service
from app.modules.fulfilment.models import Rider
from app.modules.fulfilment.schemas import RiderOut
from app.modules.users.models import User, UserRole

router = APIRouter(prefix="/riders", tags=["admin"])

AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]


class RiderIn(BaseModel):
    phone: str = Field(min_length=8, max_length=20)
    name: str | None = Field(default=None, max_length=80)
    vehicle: str = Field(default="bike", max_length=30)


@router.post(
    "", response_model=RiderOut, status_code=status.HTTP_201_CREATED, summary="Register a rider"
)
async def register(payload: RiderIn, _: AdminUser) -> RiderOut:
    phone = normalize_phone(payload.phone)
    user = await User.find_one(User.phone == phone)
    if user is None:
        user = User(
            phone=phone,
            name=payload.name,
            roles=[UserRole.CUSTOMER, UserRole.RIDER],
        )
        await user.insert()
    elif UserRole.RIDER not in user.roles:
        user.roles = [*user.roles, UserRole.RIDER]
        await user.save()

    rider = await service.register_rider(name=payload.name, vehicle=payload.vehicle, user=user)
    return RiderOut(**service.rider_summary(rider))


@router.get("", response_model=list[RiderOut], summary="The rider roster")
async def list_riders(_: AdminUser, limit: int = 50) -> list[RiderOut]:
    riders = await Rider.find().limit(limit).to_list()
    return [RiderOut(**service.rider_summary(rider)) for rider in riders]
