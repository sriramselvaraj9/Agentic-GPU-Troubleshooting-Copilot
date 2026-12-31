"""Async Qdrant client management and health probe."""

import asyncio
import time

from qdrant_client import AsyncQdrantClient

from app.core.config import Settings, get_settings
from app.schemas.health import DependencyStatus

_qdrant_client: AsyncQdrantClient | None = None


def get_qdrant_client(settings: Settings | None = None) -> AsyncQdrantClient:
    """Lazily create and return the shared async Qdrant client."""
    global _qdrant_client
    if _qdrant_client is None:
        cfg = settings or get_settings()
        target = cfg.qdrant_url.strip()
        if target == ":memory:":
            _qdrant_client = AsyncQdrantClient(location=":memory:")
        elif target.startswith("local://"):
            _qdrant_client = AsyncQdrantClient(path=target.removeprefix("local://"))
        else:
            _qdrant_client = AsyncQdrantClient(
                url=target,
                api_key=cfg.normalized_qdrant_api_key,
                timeout=int(max(1, round(cfg.healthcheck_timeout_seconds))),
            )
    return _qdrant_client


async def close_qdrant_client() -> None:
    """Close the shared Qdrant client on shutdown."""
    global _qdrant_client
    if _qdrant_client is not None:
        await _qdrant_client.close()
        _qdrant_client = None


async def check_qdrant(
    settings: Settings | None = None,
    timeout_seconds: float | None = None,
) -> DependencyStatus:
    """Verify Qdrant connectivity by listing collections."""
    cfg = settings or get_settings()
    timeout = timeout_seconds if timeout_seconds is not None else cfg.healthcheck_timeout_seconds
    start = time.perf_counter()
    try:
        client = get_qdrant_client(cfg)
        async with asyncio.timeout(timeout):
            collections_response = await client.get_collections()
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return DependencyStatus(
            name="qdrant",
            status="healthy",
            latency_ms=latency_ms,
            details={"collection_count": len(collections_response.collections)},
        )
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return DependencyStatus(
            name="qdrant",
            status="unhealthy",
            latency_ms=latency_ms,
            error=f"{type(exc).__name__}: {exc}",
        )
