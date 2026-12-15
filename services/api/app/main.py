"""Application factory: middleware, error handling, routers, lifespan."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import RequestContextMiddleware
from app.core.rate_limit import build_limiter
from app.db import client as db
from app.modules.admin.restaurants import router as admin_restaurants_router
from app.modules.admin.restaurants import zones_router as admin_zones_router
from app.modules.admin.riders import router as admin_riders_router
from app.modules.admin.router import router as admin_router
from app.modules.auth.router import router as auth_router
from app.modules.cart.router import router as cart_router
from app.modules.catalog.router import router as catalog_router
from app.modules.fulfilment.partner_router import router as partner_orders_router
from app.modules.fulfilment.rider_router import router as rider_router
from app.modules.health.router import router as health_router
from app.modules.orders.router import router as orders_router
from app.modules.partners.router import router as partner_router
from app.modules.users.router import router as users_router
from app.modules.zones.router import router as zones_router

log = get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await db.connect(settings)
        app.state.limiter = build_limiter(settings)
        log.info(
            "api_started",
            env=settings.app_env,
            docs="/docs",
            api_prefix=settings.api_prefix,
        )
        try:
            yield
        finally:
            await app.state.limiter.close()
            await db.disconnect()
            log.info("api_stopped")

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Marketplace food delivery API. Phase 0: foundation and auth.",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
    )
    app.state.settings = settings

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-Id"],
    )
    register_error_handlers(app)

    app.include_router(health_router)
    app.include_router(auth_router, prefix=settings.api_prefix)
    app.include_router(users_router, prefix=settings.api_prefix)
    app.include_router(catalog_router, prefix=settings.api_prefix)
    app.include_router(zones_router, prefix=settings.api_prefix)
    app.include_router(cart_router, prefix=settings.api_prefix)
    app.include_router(orders_router, prefix=settings.api_prefix)
    app.include_router(partner_router, prefix=settings.api_prefix)
    app.include_router(admin_router, prefix=settings.api_prefix)
    app.include_router(admin_restaurants_router, prefix=f"{settings.api_prefix}/admin")
    app.include_router(admin_zones_router, prefix=f"{settings.api_prefix}/admin")
    app.include_router(admin_riders_router, prefix=f"{settings.api_prefix}/admin")
    app.include_router(partner_orders_router, prefix=settings.api_prefix)
    app.include_router(rider_router, prefix=settings.api_prefix)

    @app.get("/", tags=["meta"])
    async def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "env": settings.app_env,
            "version": "0.1.0",
            "docs": "/docs",
            "health": "/health/ready",
        }

    return app


app = create_app()
