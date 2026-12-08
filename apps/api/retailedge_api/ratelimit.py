"""Per-user, per-tenant request limits (security finding M1).

Fixed window in Redis: INCR plus EXPIRE in one round trip. If Redis cannot be reached the API
answers 503 rather than serving unlimited requests (fail closed)."""

import time
from typing import Protocol

import redis.asyncio as redis


class RateLimitUnavailable(RuntimeError):
    """The limiter's store is unreachable; callers must fail closed."""


class RateLimiter(Protocol):
    async def hit(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        """Count one request; return (allowed, seconds until the window resets)."""
        ...


class RedisRateLimiter:
    def __init__(self, url: str) -> None:
        self.client = redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)

    async def hit(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        try:
            async with self.client.pipeline(transaction=True) as pipe:
                pipe.incr(f"ratelimit:{key}")
                pipe.expire(f"ratelimit:{key}", window, nx=True)
                pipe.ttl(f"ratelimit:{key}")
                count, _, ttl = await pipe.execute()
        except (redis.RedisError, OSError) as error:
            raise RateLimitUnavailable(str(type(error).__name__)) from error
        return int(count) <= limit, max(1, int(ttl) if int(ttl) > 0 else window)

    async def close(self) -> None:
        await self.client.aclose()


class MemoryRateLimiter:
    """Single-process limiter for tests."""

    def __init__(self) -> None:
        self.windows: dict[str, tuple[float, int]] = {}

    async def hit(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        now = time.monotonic()
        start, count = self.windows.get(key, (now, 0))
        if now - start >= window:
            start, count = now, 0
        self.windows[key] = (start, count + 1)
        return count + 1 <= limit, max(1, int(window - (now - start)))
