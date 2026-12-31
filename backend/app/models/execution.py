"""Recommendations, human approval gates, and audit execution history models."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Recommendation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Evidence-backed recommendation produced by an agent execution."""

    __tablename__ = "recommendations"
    __table_args__ = (Index("ix_recommendations_exec_category", "execution_id", "category"),)

    execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agent_executions.id", ondelete="CASCADE"),
        nullable=False,
    )
    workload_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workloads.id", ondelete="SET NULL"),
        nullable=True,
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    citations_json: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    priority: Mapped[str] = mapped_column(String(24), nullable=False, default="medium")
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    proposed_action_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)


class ExecutionApproval(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Human-in-the-loop approval record gating mutating/disruptive actions."""

    __tablename__ = "execution_approvals"
    __table_args__ = (
        Index("ix_execution_approvals_status_created", "status", "created_at"),
        Index("ix_execution_approvals_execution_id", "execution_id"),
    )

    execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agent_executions.id", ondelete="CASCADE"),
        nullable=False,
    )
    recommendation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("recommendations.id", ondelete="SET NULL"),
        nullable=True,
    )
    action_name: Mapped[str] = mapped_column(String(80), nullable=False)
    action_params_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExecutionHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit log of allowlisted diagnostic or simulated recovery actions."""

    __tablename__ = "execution_history"
    __table_args__ = (
        Index("ix_execution_history_exec_created", "execution_id", "created_at"),
        Index("ix_execution_history_status", "status"),
    )

    execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agent_executions.id", ondelete="CASCADE"),
        nullable=False,
    )
    approval_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("execution_approvals.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action_name: Mapped[str] = mapped_column(String(80), nullable=False)
    validated_args_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    sandbox_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="simulated")
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    output_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
