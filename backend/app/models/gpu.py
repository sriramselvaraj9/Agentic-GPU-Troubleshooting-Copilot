"""GPU resource inventory and time-series metric models."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class GPUResource(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracked GPU device (simulated or hardware-backed)."""

    __tablename__ = "gpu_resources"
    __table_args__ = (
        Index("ix_gpu_resources_provider_status", "provider_type", "status"),
        Index("ix_gpu_resources_model", "gpu_model"),
    )

    external_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    gpu_model: Mapped[str] = mapped_column(String(80), nullable=False)
    vram_total_mb: Mapped[int] = mapped_column(Integer, nullable=False)
    compute_capability: Mapped[str | None] = mapped_column(String(16), nullable=True)
    hourly_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="available")
    provider_type: Mapped[str] = mapped_column(String(32), nullable=False, default="simulated")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    metrics = relationship("GPUMetric", back_populates="gpu", cascade="all, delete-orphan")
    workloads = relationship("Workload", back_populates="gpu")


class GPUMetric(Base, UUIDPrimaryKeyMixin):
    """Time-series utilization and telemetry snapshot for a GPU."""

    __tablename__ = "gpu_metrics"
    __table_args__ = (
        Index("ix_gpu_metrics_gpu_recorded_at", "gpu_id", "recorded_at"),
        Index("ix_gpu_metrics_recorded_at", "recorded_at"),
    )

    gpu_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("gpu_resources.id", ondelete="CASCADE"),
        nullable=False,
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    utilization_pct: Mapped[float] = mapped_column(Float, nullable=False)
    memory_used_mb: Mapped[int] = mapped_column(Integer, nullable=False)
    memory_available_mb: Mapped[int] = mapped_column(Integer, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    power_watts: Mapped[float | None] = mapped_column(Float, nullable=True)
    cpu_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ram_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    gpu = relationship("GPUResource", back_populates="metrics")
