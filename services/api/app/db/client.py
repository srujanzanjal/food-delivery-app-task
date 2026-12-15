"""MongoDB connection and document registration."""

from __future__ import annotations

from beanie import init_beanie
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.modules.auth.models import OtpRequest, Session
from app.modules.cart.models import Cart
from app.modules.catalog.models import (
    MenuCategory,
    MenuItem,
    Restaurant,
    RestaurantStaff,
    ServiceabilityZone,
)
from app.modules.fulfilment.models import Delivery, Rider
from app.modules.orders.models import Counter, IdempotencyRecord, Order
from app.modules.users.models import Address, User

log = get_logger(__name__)

_client: AsyncMongoClient | None = None
_database: AsyncDatabase | None = None

DOCUMENT_MODELS = [
    User,
    Address,
    OtpRequest,
    Session,
    ServiceabilityZone,
    Restaurant,
    RestaurantStaff,
    MenuCategory,
    MenuItem,
    Cart,
    Order,
    Counter,
    IdempotencyRecord,
    Rider,
    Delivery,
]


async def connect(settings: Settings | None = None) -> None:
    global _client, _database
    settings = settings or get_settings()
    _client = AsyncMongoClient(
        settings.mongo_uri,
        tz_aware=True,
        serverSelectionTimeoutMS=5000,
        appname=f"fooddelivery-api/{settings.app_env}",
    )
    await _client.admin.command("ping")
    _database = _client[settings.mongo_db]
    await init_beanie(database=_database, document_models=DOCUMENT_MODELS)
    log.info("mongo_connected", database=settings.mongo_db, models=len(DOCUMENT_MODELS))


async def disconnect() -> None:
    global _client, _database
    if _client is not None:
        await _client.close()
    _client = None
    _database = None


def get_client() -> AsyncMongoClient:
    if _client is None:
        raise RuntimeError("Mongo client is not connected")
    return _client


def get_database() -> AsyncDatabase:
    if _database is None:
        raise RuntimeError("Mongo database is not connected")
    return _database


async def ping() -> bool:
    try:
        await get_client().admin.command("ping")
        return True
    except Exception:  # noqa: BLE001 - readiness probe reports, never raises
        return False
