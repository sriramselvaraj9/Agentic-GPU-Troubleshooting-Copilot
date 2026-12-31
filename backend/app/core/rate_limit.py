"""Redis-backed fixed-window rate limiter with fail-open fallback for resilience."""

import logging
import time

from fastapi import HTTPException, Request, status

from app.core.redis_client import get_redis_client

logger = logging.getLogger(__name__)


async def enforce_rate_limit(
    request: Request,
    *,
    bucket: str = "global",
    limit_per_minute: int | None = None,
) -> None:
    """Enforce per-client-IP rate limiting using Redis INCR + EXPIRE."""
    settings = request.app.state.settings
    limit = limit_per_minute or settings.rate_limit_requests_per_minute
    client_host = request.client.host if request.client else "unknown"
    window = int(time.time() // 60)
    key = f"ratelimit:{bucket}:{client_host}:{window}"

    try:
        redis = get_redis_client(settings)
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, 65)
        if count > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please retry shortly.",
            )
    except HTTPException:
        raise
    except Exception as exc:
        # Avoid taking down the API if Redis is temporarily unavailable
        logger.warning("Rate limiter skipped due to Redis error", extra={"error": str(exc)})
