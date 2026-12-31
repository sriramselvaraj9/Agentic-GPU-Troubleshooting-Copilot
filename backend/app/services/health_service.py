"""Service logic aggregating liveness and dependency readiness checks."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from app.core.config import Settings
from app.core.database import check_postgres
from app.core.qdrant_client import check_qdrant
from app.core.redis_client import check_redis
from app.schemas.health import DependencyStatus, LivenessResponse, ReadinessResponse

DependencyCheck = Callable[[], Awaitable[DependencyStatus]]


class HealthService:
    """Computes service liveness and concurrent dependency readiness."""

    def __init__(
        self,
        settings: Settings,
        checks: list[DependencyCheck] | None = None,
    ) -> None:
        self._settings = settings
        self._checks: list[DependencyCheck] = (
            checks
            if checks is not None
            else [
                lambda: check_postgres(settings=self._settings),
                lambda: check_redis(settings=self._settings),
                lambda: check_qdrant(settings=self._settings),
            ]
        )

    def get_liveness(self) -> LivenessResponse:
        """Return lightweight liveness info without hitting external services."""
        return LivenessResponse(
            status="ok",
            service=self._settings.app_name,
            version=self._settings.app_version,
            environment=self._settings.app_env,
            llm_provider=self._settings.llm_provider,
            gpu_provider=self._settings.gpu_provider,
            is_simulated_gpu=self._settings.is_simulated_gpu,
            timestamp=datetime.now(UTC),
        )

    async def get_readiness(self) -> tuple[ReadinessResponse, bool]:
        """Run all dependency probes concurrently and determine readiness."""
        results = list(await asyncio.gather(*(check() for check in self._checks)))
        all_healthy = all(item.status == "healthy" for item in results)
        response = ReadinessResponse(
            status="ready" if all_healthy else "degraded",
            service=self._settings.app_name,
            version=self._settings.app_version,
            timestamp=datetime.now(UTC),
            dependencies=results,
        )
        return response, all_healthy
