"""Profile and saved-address routes."""

from __future__ import annotations

from beanie import SortDirection
from fastapi import APIRouter, status

from app.core.errors import NotFoundError
from app.core.security import utc_now
from app.db.ids import parse_object_id
from app.modules.auth.deps import CurrentUser
from app.modules.users.models import Address, GeoPoint, UserOut, to_user_out
from app.modules.users.schemas import AddressIn, AddressOut, ProfileUpdateIn

router = APIRouter(tags=["me"])


def _address_out(address: Address) -> AddressOut:
    return AddressOut(
        id=str(address.id),
        label=address.label,
        line1=address.line1,
        line2=address.line2,
        city=address.city,
        pincode=address.pincode,
        latitude=address.location.coordinates[1],
        longitude=address.location.coordinates[0],
        instructions=address.instructions,
    )


@router.get("/me", response_model=UserOut)
async def read_me(user: CurrentUser) -> UserOut:
    return to_user_out(user)


@router.patch("/me", response_model=UserOut)
async def update_me(payload: ProfileUpdateIn, user: CurrentUser) -> UserOut:
    if payload.name is not None:
        user.name = payload.name
    if payload.email is not None:
        user.email = payload.email
    user.updated_at = utc_now()
    await user.save()
    return to_user_out(user)


@router.get("/me/addresses", response_model=list[AddressOut])
async def list_addresses(user: CurrentUser) -> list[AddressOut]:
    query = Address.find(Address.user_id == str(user.id))
    addresses = await query.sort(("created_at", SortDirection.ASCENDING)).to_list()
    return [_address_out(a) for a in addresses]


@router.post("/me/addresses", response_model=AddressOut, status_code=status.HTTP_201_CREATED)
async def create_address(payload: AddressIn, user: CurrentUser) -> AddressOut:
    address = Address(
        user_id=str(user.id),
        label=payload.label,
        line1=payload.line1,
        line2=payload.line2,
        city=payload.city,
        pincode=payload.pincode,
        location=GeoPoint(coordinates=[payload.longitude, payload.latitude]),
        instructions=payload.instructions,
    )
    await address.insert()
    if user.default_address_id is None:
        user.default_address_id = str(address.id)
        await user.save()
    return _address_out(address)


@router.delete("/me/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_address(address_id: str, user: CurrentUser) -> None:
    oid = parse_object_id(address_id, what="Address")
    address = await Address.find_one(Address.id == oid, Address.user_id == str(user.id))
    if address is None:
        raise NotFoundError("Address not found")
    await address.delete()
    if user.default_address_id == address_id:
        user.default_address_id = None
        await user.save()
