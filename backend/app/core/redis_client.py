"""Async Redis client management and health probe."""

import asyncio
import time

from redis.asyncio import Redis

from app.core.config import Settings, get_settings
from app.schemas.health import DependencyStatus

_redis_client: Redis | None = None


def get_redis_client(settings: Settings | None = None) -> Redis:
    """Lazily create and return the shared async Redis client."""
    global _redis_client
    if _redis_client is None:
        cfg = settings or get_settings()
        _redis_client = Redis.from_url(
            cfg.redis_url,
            decode_responses=True,
            socket_connect_timeout=cfg.healthcheck_timeout_seconds,
            socket_timeout=cfg.healthcheck_timeout_seconds,
        )
    return _redis_client


async def close_redis_client() -> None:
    """Close the shared Redis client on shutdown."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


async def check_redis(
    settings: Settings | None = None,
    timeout_seconds: float | None = None,
) -> DependencyStatus:
    """Verify Redis connectivity using PING."""
    cfg = settings or get_settings()
    timeout = timeout_seconds if timeout_seconds is not None else cfg.healthcheck_timeout_seconds
    start = time.perf_counter()
    try:
        client = get_redis_client(cfg)
        async with asyncio.timeout(timeout):
            pong = await client.ping()
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return DependencyStatus(
            name="redis",
            status="healthy" if pong else "unhealthy",
            latency_ms=latency_ms,
            details={"ping": bool(pong)},
        )
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return DependencyStatus(
            name="redis",
            status="unhealthy",
            latency_ms=latency_ms,
            error=f"{type(exc).__name__}: {exc}",
        )
