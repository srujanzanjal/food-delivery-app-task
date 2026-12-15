"""Factories for catalogue tests: a zone, a restaurant with a menu, a user with roles."""

from __future__ import annotations

from app.core.geo import GeoPoint
from app.modules.catalog.models import (
    AddressLine,
    MenuCategory,
    MenuItem,
    OptionChoice,
    OptionGroup,
    Restaurant,
    RestaurantStaff,
    RestaurantStatus,
    ServiceabilityZone,
)
from app.modules.users.models import User, UserRole

ZONE_RING = [
    [73.7500, 18.5300],
    [73.8300, 18.5300],
    [73.8300, 18.6000],
    [73.7500, 18.6000],
    [73.7500, 18.5300],
]

# Inside the test zone, near Baner.
INSIDE = (18.5596, 73.7808)
# Outside the test zone.
OUTSIDE = (19.0760, 72.8777)


async def create_user(
    phone: str = "+919876543210",
    *,
    name: str = "Test User",
    roles: list[UserRole] | None = None,
) -> User:
    user = User(phone=phone, name=name, roles=roles or [UserRole.CUSTOMER])
    await user.insert()
    return user


async def create_zone(
    *,
    city: str = "Pune",
    name: str = "Baner",
    center: tuple[float, float] = (18.5596, 73.7808),
    active: bool = True,
) -> ServiceabilityZone:
    zone = ServiceabilityZone(
        city=city,
        name=name,
        boundary={"type": "Polygon", "coordinates": [ZONE_RING]},
        center=GeoPoint.from_lat_lng(*center),
        active=active,
    )
    await zone.insert()
    return zone


async def create_restaurant(
    *,
    owner: User,
    zone: ServiceabilityZone | None,
    name: str = "Test Kitchen",
    slug: str = "test-kitchen",
    status: RestaurantStatus = RestaurantStatus.LIVE,
    latitude: float = 18.5596,
    longitude: float = 73.7808,
    cuisines: list[str] | None = None,
    veg_only: bool = False,
    rating: float = 4.4,
    prep_time_min: int = 20,
    is_open_override: bool | None = True,
    opens_at: str = "08:00",
    closes_at: str = "23:30",
) -> Restaurant:
    restaurant = Restaurant(
        name=name,
        slug=slug,
        owner_user_id=str(owner.id),
        cuisines=cuisines or ["North Indian"],
        description=f"{name} for tests",
        veg_only=veg_only,
        location=GeoPoint.from_lat_lng(latitude, longitude),
        address=AddressLine(line1="1 Test Road", city="Pune", pincode="411045"),
        zone_id=str(zone.id) if zone else None,
        status=status,
        fssai_license="1152299800011",
        prep_time_min=prep_time_min,
        min_order_paise=19900,
        packaging_fee_paise=1500,
        rating_avg=rating,
        rating_count=100,
        opens_at=opens_at,
        closes_at=closes_at,
        is_open_override=is_open_override,
    )
    await restaurant.insert()
    await RestaurantStaff(
        restaurant_id=str(restaurant.id), user_id=str(owner.id), role="owner"
    ).insert()
    return restaurant


async def add_menu(
    restaurant: Restaurant,
    *,
    section: str = "Mains",
    dishes: list[tuple[str, int, bool]] | None = None,
) -> tuple[MenuCategory, list[MenuItem]]:
    category = MenuCategory(restaurant_id=str(restaurant.id), name=section, sort_order=0)
    await category.insert()

    items: list[MenuItem] = []
    for order, (name, price, veg) in enumerate(
        dishes or [("Paneer Tikka", 32000, True), ("Butter Chicken", 42000, False)]
    ):
        groups = (
            [
                OptionGroup(
                    name="Portion",
                    min_select=1,
                    max_select=1,
                    choices=[
                        OptionChoice(name="Half", delta_paise=-5000),
                        OptionChoice(name="Full", delta_paise=0),
                    ],
                )
            ]
            if name == "Biryani"
            else []
        )
        item = MenuItem(
            restaurant_id=str(restaurant.id),
            category_id=str(category.id),
            name=name,
            description=f"{name} description",
            price_paise=price,
            veg=veg,
            available=True,
            option_groups=groups,
            sort_order=order,
        )
        await item.insert()
        items.append(item)
    return category, items
