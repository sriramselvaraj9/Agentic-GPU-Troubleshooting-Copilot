"""GPU resource, metric, and VRAM estimation schemas."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GPUResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    external_id: str
    name: str
    gpu_model: str
    vram_total_mb: int
    vram_total_gb: float = 0.0
    compute_capability: str | None = None
    hourly_cost_usd: float | None = None
    status: str
    provider_type: str
    is_simulated: bool
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class GPUMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    gpu_id: uuid.UUID
    recorded_at: datetime
    utilization_pct: float
    memory_used_mb: int
    memory_available_mb: int
    temperature_c: float
    power_watts: float | None = None
    cpu_utilization_pct: float
    ram_utilization_pct: float
    is_simulated: bool


class GPUDetailResponse(GPUResourceResponse):
    latest_metric: GPUMetricResponse | None = None


class VRAMEstimateSchema(BaseModel):
    weights_gb: float
    gradients_gb: float
    optimizer_gb: float
    activations_gb: float
    cuda_overhead_gb: float
    subtotal_gb: float
    safety_margin_gb: float
    total_required_gb: float
    precision: str
    optimizer: str
    training_mode: str
    safety_margin_pct: float
    assumptions: list[str]


class GPUFitSchema(BaseModel):
    gpu_id: str
    gpu_model: str
    vram_total_gb: float
    required_gb: float
    headroom_gb: float
    estimated_vram_util_pct: float
    fits: bool
    fit_tier: str
