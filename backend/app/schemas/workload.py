"""Workload request, response, and deterministic analysis schemas."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.gpu import GPUFitSchema, VRAMEstimateSchema

FrameworkType = Literal["pytorch", "tensorflow", "jax", "other"]
PrecisionType = Literal["fp32", "fp16", "bf16", "int8"]
OptimizerType = Literal["adamw", "adam", "sgd_momentum", "sgd", "adafactor", "none"]
TrainingModeType = Literal["training", "inference"]
WorkloadStatusType = Literal["pending", "running", "completed", "failed", "stopped"]


class WorkloadCreate(BaseModel):
    project_id: uuid.UUID | None = None
    gpu_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=160)
    framework: FrameworkType = "pytorch"
    model_type: str = Field(min_length=2, max_length=64)
    model_size_params_b: float = Field(gt=0.0, le=2000.0)
    dataset_size_gb: float = Field(default=1.0, ge=0.0, le=1_000_000.0)
    batch_size: int = Field(default=8, ge=1, le=4096)
    sequence_length: int | None = Field(default=2048, ge=0, le=1_048_576)
    epochs: int = Field(default=1, ge=1, le=10000)
    precision: PrecisionType = "bf16"
    optimizer: OptimizerType = "adamw"
    training_mode: TrainingModeType = "training"
    num_workers: int = Field(default=4, ge=0, le=256)
    gradient_accumulation_steps: int = Field(default=1, ge=1, le=1024)
    gradient_checkpointing: bool = False
    trainable_fraction: float = Field(default=1.0, gt=0.0, le=1.0)
    status: WorkloadStatusType = "pending"
    duration_seconds: int | None = Field(default=None, ge=0)
    config_json: dict[str, Any] = Field(default_factory=dict)


class WorkloadUpdate(BaseModel):
    gpu_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=2, max_length=160)
    batch_size: int | None = Field(default=None, ge=1, le=4096)
    sequence_length: int | None = Field(default=None, ge=0, le=1_048_576)
    epochs: int | None = Field(default=None, ge=1, le=10000)
    precision: PrecisionType | None = None
    optimizer: OptimizerType | None = None
    num_workers: int | None = Field(default=None, ge=0, le=256)
    gradient_accumulation_steps: int | None = Field(default=None, ge=1, le=1024)
    gradient_checkpointing: bool | None = None
    trainable_fraction: float | None = Field(default=None, gt=0.0, le=1.0)
    status: WorkloadStatusType | None = None
    duration_seconds: int | None = Field(default=None, ge=0)
    config_json: dict[str, Any] | None = None


class WorkloadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    gpu_id: uuid.UUID | None
    name: str
    framework: str
    model_type: str
    model_size_params_b: float
    dataset_size_gb: float
    batch_size: int
    sequence_length: int | None
    epochs: int
    precision: str
    optimizer: str
    training_mode: str
    num_workers: int
    gradient_accumulation_steps: int
    gradient_checkpointing: bool
    trainable_fraction: float
    status: str
    duration_seconds: int | None
    config_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class WorkloadAnalysisResponse(BaseModel):
    workload_id: uuid.UUID
    workload_name: str
    effective_batch_size: int
    vram_estimate: VRAMEstimateSchema
    gpu_compatibility: list[GPUFitSchema]
    recommended_gpu_model: str | None
    config_warnings: list[str]
    is_simulated_inventory: bool
