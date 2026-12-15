"""Seed a development database with one Pune zone, five restaurants and menus.

    python -m scripts.seed --reset

Idempotent: without --reset it stops if restaurants already exist. With --reset
it clears the catalogue collections first, leaving users alone.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import timedelta

from app.core.config import get_settings
from app.core.geo import GeoPoint
from app.core.security import utc_now
from app.db import client as db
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
from app.modules.fulfilment.models import Rider, RiderStatus
from app.modules.users.models import User, UserRole

DISH_IMAGES = {
    "Koliwada Prawns": "dish-koliwada-prawns.jpg",
    "Malvani Chicken Curry": "dish-malvani-chicken-curry.jpg",
    "Masala Dosa": "dish-masala-dosa.jpg",
    "Millet Thali": "dish-millet-thali.jpg",
    "Paneer Tikka": "dish-paneer-tikka.jpg",
    "Butter Chicken": "dish-butter-chicken.jpg",
    "Hyderabadi Chicken Biryani": "dish-hyderabadi-biryani.jpg",
    "Veg Dum Biryani": "dish-hyderabadi-biryani.jpg",
    "Mutton Dum Biryani": "dish-mutton-biryani.jpg",
}

ZONE_CENTER = (18.5596, 73.7808)

# A rough Baner, Balewadi and Aundh rectangle for local work.
ZONE_RING = [
    [73.7500, 18.5300],
    [73.8300, 18.5300],
    [73.8300, 18.6000],
    [73.7500, 18.6000],
]

RESTAURANTS = [
    {
        "name": "Konkani Spice",
        "slug": "konkani-spice",
        "image": "konkani-spice-cover.jpg",
        "cuisines": ["Coastal", "Maharashtrian", "Seafood"],
        "description": "Malvani curries, koliwada fry and solkadhi, cooked to order.",
        "lat": 18.5615,
        "lng": 73.7789,
        "prep": 25,
        "rating": 4.5,
        "rating_count": 1284,
        "min_order": 19900,
        "packaging": 1500,
        "veg_only": False,
        "closes_at": "23:30",
        "menu": {
            "Starters": [
                ("Koliwada Prawns", 34000, False, "Crisp semolina prawns with lime"),
                ("Bombil Fry", 32000, False, "Bombay duck, rava fried"),
                ("Kothimbir Vadi", 18000, True, "Steamed coriander cakes, pan seared"),
            ],
            "Mains": [
                ("Malvani Chicken Curry", 38000, False, "Coconut and kokum gravy"),
                ("Surmai Thali", 45000, False, "Fried surmai, rice, solkadhi, bhakri"),
                ("Veg Kolhapuri", 30000, True, "Seasonal vegetables, fiery gravy"),
            ],
            "Drinks": [("Solkadhi", 9000, True, "Kokum and coconut milk")],
        },
    },
    {
        "name": "Green Leaf Kitchen",
        "slug": "green-leaf-kitchen",
        "image": "green-leaf-kitchen-cover.jpg",
        "cuisines": ["Pure Veg", "South Indian", "Healthy"],
        "description": "Pure vegetarian kitchen with a rotating millet thali.",
        "lat": 18.5672,
        "lng": 73.7742,
        "prep": 20,
        "rating": 4.3,
        "rating_count": 842,
        "min_order": 14900,
        "packaging": 1000,
        "veg_only": True,
        "closes_at": "22:30",
        "menu": {
            "Thali": [
                ("Millet Thali", 28000, True, "Four bowls, two rotis, rice, buttermilk"),
                ("South Indian Thali", 26000, True, "Sambar, rasam, poriyal, curd rice"),
            ],
            "Breakfast": [
                ("Masala Dosa", 16000, True, "Ghee roast, potato masala"),
                ("Idli Sambar", 12000, True, "Three idlis, sambar, podi"),
            ],
        },
    },
    {
        "name": "Punjabi Tadka",
        "slug": "punjabi-tadka",
        "image": "punjabi-tadka-cover.jpg",
        "cuisines": ["North Indian", "Mughlai"],
        "description": "Tandoor breads and slow cooked curries since 1998.",
        "lat": 18.5489,
        "lng": 73.7925,
        "prep": 30,
        "rating": 4.2,
        "rating_count": 2140,
        "min_order": 24900,
        "packaging": 2000,
        "veg_only": False,
        "closes_at": "23:00",
        "menu": {
            "Tandoor": [
                ("Paneer Tikka", 32000, True, "Charred cottage cheese, achari marinade"),
                ("Chicken Malai Tikka", 36000, False, "Cream and cardamom marinade"),
            ],
            "Curries": [
                ("Dal Makhani", 29000, True, "Black lentils, overnight simmer"),
                ("Butter Chicken", 42000, False, "Tomato and cream, house masala"),
            ],
            "Breads": [("Butter Naan", 6000, True, "Tandoor baked")],
        },
    },
    {
        "name": "Biryani Adda",
        "slug": "biryani-adda",
        "image": "biryani-adda-cover.jpg",
        "cuisines": ["Biryani", "Hyderabadi", "Kebabs"],
        "description": "Dum biryani in sealed handis, with mirchi ka salan.",
        "lat": 18.5735,
        "lng": 73.7860,
        "prep": 35,
        "rating": 4.6,
        "rating_count": 3567,
        "min_order": 29900,
        "packaging": 2500,
        "veg_only": False,
        "closes_at": "00:30",
        "menu": {
            "Biryani": [
                ("Hyderabadi Chicken Biryani", 38000, False, "Long grain basmati, saffron, raita"),
                ("Mutton Dum Biryani", 48000, False, "Slow cooked mutton, fried onion"),
                ("Veg Dum Biryani", 30000, True, "Seasonal vegetables, mint"),
            ],
            "Sides": [
                ("Mirchi Ka Salan", 10000, True, "Peanut and sesame gravy"),
                ("Double Ka Meetha", 14000, True, "Bread pudding with saffron"),
            ],
        },
    },
    {
        "name": "The Morning Fork",
        "slug": "the-morning-fork",
        "image": "the-morning-fork-cover.jpg",
        "cuisines": ["Cafe", "Breakfast", "Bakery"],
        "description": "All-day breakfast that really does close at three.",
        "lat": 18.5525,
        "lng": 73.7655,
        "prep": 18,
        "rating": 4.4,
        "rating_count": 512,
        "min_order": 19900,
        "packaging": 1200,
        "veg_only": False,
        "closes_at": "15:00",
        "menu": {
            "Breakfast": [
                ("Eggs Benedict", 34000, False, "Poached eggs, hollandaise, sourdough"),
                ("Shakshuka", 32000, True, "Baked eggs, tomato, feta"),
                ("Banana Pancakes", 28000, True, "Three stack, maple butter"),
            ],
            "Coffee": [
                ("Filter Coffee", 12000, True, "Chicory blend"),
                ("Cappuccino", 16000, True, ""),
            ],
        },
    },
]


async def build_menu(restaurant: Restaurant) -> None:
    for order, (section, dishes) in enumerate(
        next(r for r in RESTAURANTS if r["slug"] == restaurant.slug)["menu"].items()
    ):
        category = MenuCategory(restaurant_id=str(restaurant.id), name=section, sort_order=order)
        await category.insert()
        for item_order, (name, price, veg, description) in enumerate(dishes):
            groups: list[OptionGroup] = []
            if name in {"Hyderabadi Chicken Biryani", "Veg Dum Biryani"}:
                groups = [
                    OptionGroup(
                        name="Portion",
                        min_select=1,
                        max_select=1,
                        choices=[
                            OptionChoice(name="Half", delta_paise=-8000),
                            OptionChoice(name="Full", delta_paise=0),
                        ],
                    )
                ]
            if name == "Butter Naan":
                groups = [
                    OptionGroup(
                        name="Add butter",
                        min_select=0,
                        max_select=1,
                        choices=[
                            OptionChoice(name="Extra butter", delta_paise=2000),
                            OptionChoice(name="Plain", delta_paise=0),
                        ],
                    )
                ]
            await MenuItem(
                restaurant_id=str(restaurant.id),
                category_id=str(category.id),
                name=name,
                description=description or None,
                price_paise=price,
                veg=veg,
                available=True,
                image_key=DISH_IMAGES.get(name),
                option_groups=groups,
                sort_order=item_order,
            ).insert()


async def seed(reset: bool) -> None:
    settings = get_settings()
    await db.connect(settings)
    try:
        existing = await Restaurant.find().count()
        if existing and not reset:
            print(f"{existing} restaurants already present. Use --reset to rebuild.")
            return

        if reset:
            # Drop the whole database, indexes included, then reconnect so Beanie
            # rebuilds them from the current model definitions.
            await db.get_client().drop_database(settings.mongo_db)
            await db.disconnect()
            await db.connect(settings)
            print("Database reset.")

        zone = ServiceabilityZone(
            city="Pune",
            name="Baner and Balewadi",
            boundary={"type": "Polygon", "coordinates": [ZONE_RING + [ZONE_RING[0]]]},
            center=GeoPoint.from_lat_lng(*ZONE_CENTER),
            base_delivery_fee_paise=2500,
            per_km_fee_paise=700,
            max_delivery_radius_km=8,
        )
        await zone.insert()

        admin = await User.find_one(User.phone == "+919000000001")
        if admin is None:
            admin = User(phone="+919000000001", name="Ops Admin", roles=[UserRole.ADMIN])
            await admin.insert()
        elif UserRole.ADMIN not in admin.roles:
            admin.roles = [*admin.roles, UserRole.ADMIN]
            await admin.save()

        partner = await User.find_one(User.phone == "+919000000002")
        if partner is None:
            partner = User(phone="+919000000002", name="Konkani Owner", roles=[UserRole.PARTNER])
            await partner.insert()
        elif UserRole.PARTNER not in partner.roles:
            partner.roles = [*partner.roles, UserRole.PARTNER]
            await partner.save()

        for index, spec in enumerate(RESTAURANTS):
            owner = partner if index == 0 else admin
            restaurant = Restaurant(
                name=spec["name"],
                slug=spec["slug"],
                owner_user_id=str(owner.id),
                cuisines=spec["cuisines"],
                description=spec["description"],
                veg_only=spec["veg_only"],
                location=GeoPoint.from_lat_lng(spec["lat"], spec["lng"]),
                address=AddressLine(
                    line1=f"Shop {index + 3}, Baner Road", city="Pune", pincode="411045"
                ),
                zone_id=str(zone.id),
                status=RestaurantStatus.LIVE,
                fssai_license=f"11522998000{index + 1}",
                prep_time_min=spec["prep"],
                min_order_paise=spec["min_order"],
                packaging_fee_paise=spec["packaging"],
                rating_avg=spec["rating"],
                rating_count=spec["rating_count"],
                opens_at="08:00",
                closes_at=spec["closes_at"],
                image_key=spec["image"],
                approved_at=utc_now() - timedelta(days=30),
            )
            await restaurant.insert()
            await RestaurantStaff(
                restaurant_id=str(restaurant.id), user_id=str(owner.id), role="owner"
            ).insert()
            await build_menu(restaurant)
            print(f"  {restaurant.name} ({restaurant.slug})")

        rider_user = await User.find_one(User.phone == "+919000000030")
        if rider_user is None:
            rider_user = User(
                phone="+919000000030",
                name="Ravi Rider",
                roles=[UserRole.CUSTOMER, UserRole.RIDER],
            )
            await rider_user.insert()
        elif UserRole.RIDER not in rider_user.roles:
            rider_user.roles = [*rider_user.roles, UserRole.RIDER]
            await rider_user.save()
        if await Rider.find_one(Rider.user_id == str(rider_user.id)) is None:
            await Rider(
                user_id=str(rider_user.id),
                name="Ravi Rider",
                vehicle="bike",
                status=RiderStatus.OFFLINE,
            ).insert()

        print(f"Seeded {len(RESTAURANTS)} restaurants in zone '{zone.name}'.")
        print("Admin login:   +919000000001")
        print("Partner login: +919000000002 (Konkani Spice), +919000000003 .. +919000000026")
        print("Rider login:   +919000000030 (Ravi Rider)")
    finally:
        await db.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the catalogue")
    parser.add_argument("--reset", action="store_true", help="clear catalogue collections first")
    args = parser.parse_args()
    asyncio.run(seed(args.reset))
