"""Schemas for liveness and readiness endpoints."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class DependencyStatus(BaseModel):
    """Health status for a single infrastructure dependency."""

    name: str
    status: Literal["healthy", "unhealthy"]
    latency_ms: float = Field(ge=0.0)
    error: str | None = None
    details: dict[str, Any] | None = None


class LivenessResponse(BaseModel):
    """Response payload for GET /health."""

    status: Literal["ok"]
    service: str
    version: str
    environment: str
    llm_provider: str
    gpu_provider: str
    is_simulated_gpu: bool
    timestamp: datetime


class ReadinessResponse(BaseModel):
    """Response payload for GET /health/ready."""

    status: Literal["ready", "degraded"]
    service: str
    version: str
    timestamp: datetime
    dependencies: list[DependencyStatus]
