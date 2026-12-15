"""Rate limiting with a Redis front end and an in-process fallback.

Redis is the right place for counters once there is more than one API replica.
Without REDIS_URL the limiter keeps counters in memory, which is honest for a
single dev box and wrong for a fleet: each replica would count on its own.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Protocol

from fastapi import Request

from app.core.config import Settings
from app.core.errors import RateLimitedError
from app.core.logging import get_logger

log = get_logger(__name__)

_LUA_INCR_WINDOW = """
local current = redis.call('INCR', KEYS[1])
if redis.call('TTL', KEYS[1]) < 0 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return {current, redis.call('TTL', KEYS[1])}
"""


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int


class RateLimiter(Protocol):
    async def hit(self, key: str, *, limit: int, window_seconds: int) -> RateLimitResult: ...

    async def close(self) -> None: ...


class NullRateLimiter:
    async def hit(self, key: str, *, limit: int, window_seconds: int) -> RateLimitResult:
        return RateLimitResult(True, limit, limit, 0)

    async def close(self) -> None:
        return None


class MemoryRateLimiter:
    """Fixed window counters. Good enough for local development and tests."""

    def __init__(self) -> None:
        self._counters: dict[str, tuple[float, int]] = {}
        self._lock = asyncio.Lock()

    async def hit(self, key: str, *, limit: int, window_seconds: int) -> RateLimitResult:
        now = time.monotonic()
        async with self._lock:
            if len(self._counters) > 10_000:
                self._counters = {
                    k: v for k, v in self._counters.items() if now - v[0] < window_seconds
                }
            started_at, count = self._counters.get(key, (now, 0))
            if now - started_at >= window_seconds:
                started_at, count = now, 0
            count += 1
            self._counters[key] = (started_at, count)
            retry_after = max(1, int(window_seconds - (now - started_at)))
        allowed = count <= limit
        return RateLimitResult(allowed, limit, max(0, limit - count), retry_after)

    async def close(self) -> None:
        self._counters.clear()


class RedisRateLimiter:
    def __init__(self, redis_url: str) -> None:
        from redis.asyncio import Redis

        self._redis = Redis.from_url(redis_url, decode_responses=True)

    async def hit(self, key: str, *, limit: int, window_seconds: int) -> RateLimitResult:
        count, ttl = await self._redis.eval(_LUA_INCR_WINDOW, 1, f"rl:{key}", window_seconds)
        count = int(count)
        ttl = int(ttl) if int(ttl) > 0 else window_seconds
        return RateLimitResult(count <= limit, limit, max(0, limit - count), ttl)

    async def close(self) -> None:
        await self._redis.aclose()


class FallbackRateLimiter:
    """Uses Redis while it answers, keeps serving if it stops."""

    def __init__(self, primary: RateLimiter, fallback: RateLimiter) -> None:
        self._primary = primary
        self._fallback = fallback
        self._degraded = False

    async def hit(self, key: str, *, limit: int, window_seconds: int) -> RateLimitResult:
        try:
            result = await self._primary.hit(key, limit=limit, window_seconds=window_seconds)
        except Exception as exc:  # noqa: BLE001 - any Redis failure degrades, never 500s
            if not self._degraded:
                log.warning("rate_limiter_degraded", error=type(exc).__name__)
                self._degraded = True
            return await self._fallback.hit(key, limit=limit, window_seconds=window_seconds)
        if self._degraded:
            log.info("rate_limiter_recovered")
            self._degraded = False
        return result

    async def close(self) -> None:
        await self._primary.close()
        await self._fallback.close()


def build_limiter(settings: Settings) -> RateLimiter:
    if not settings.rate_limit_enabled:
        log.info("rate_limiter_disabled")
        return NullRateLimiter()
    if settings.redis_url:
        log.info("rate_limiter_redis")
        return FallbackRateLimiter(RedisRateLimiter(settings.redis_url), MemoryRateLimiter())
    log.warning("rate_limiter_memory", reason="REDIS_URL not set; counters are per process")
    return MemoryRateLimiter()


async def enforce_rate_limit(
    request: Request, *, key: str, limit: int, window_seconds: int
) -> RateLimitResult:
    limiter: RateLimiter = request.app.state.limiter
    result = await limiter.hit(key, limit=limit, window_seconds=window_seconds)
    if not result.allowed:
        raise RateLimitedError(
            "Too many requests, try again shortly",
            details={"retry_after": result.retry_after},
            headers={"Retry-After": str(result.retry_after)},
        )
    return result
