"""ML workload model."""

import uuid
from typing import Any

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Workload(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Submitted ML training or inference workload configuration."""

    __tablename__ = "workloads"
    __table_args__ = (
        Index("ix_workloads_project_status", "project_id", "status"),
        Index("ix_workloads_status_created", "status", "created_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gpu_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("gpu_resources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    framework: Mapped[str] = mapped_column(String(32), nullable=False, default="pytorch")
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)
    model_size_params_b: Mapped[float] = mapped_column(Float, nullable=False)
    dataset_size_gb: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    batch_size: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    sequence_length: Mapped[int | None] = mapped_column(Integer, nullable=True, default=2048)
    epochs: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    precision: Mapped[str] = mapped_column(String(16), nullable=False, default="bf16")
    optimizer: Mapped[str] = mapped_column(String(32), nullable=False, default="adamw")
    training_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="training")
    num_workers: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    gradient_accumulation_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    gradient_checkpointing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    trainable_fraction: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    project = relationship("Project", back_populates="workloads")
    gpu = relationship("GPUResource", back_populates="workloads")
