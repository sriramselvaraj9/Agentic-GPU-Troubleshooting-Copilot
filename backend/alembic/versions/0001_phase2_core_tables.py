"""Phase 2 core tables: users, projects, gpu_resources, gpu_metrics, workloads.

Revision ID: 0001_phase2_core
Revises: None
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_phase2_core"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="viewer"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role_active", "users", ["role", "is_active"], unique=False)

    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_projects_owner_id", "projects", ["owner_id"], unique=False)
    op.create_index("ix_projects_owner_name", "projects", ["owner_id", "name"], unique=False)

    op.create_table(
        "gpu_resources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("external_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("gpu_model", sa.String(length=80), nullable=False),
        sa.Column("vram_total_mb", sa.Integer(), nullable=False),
        sa.Column("compute_capability", sa.String(length=16), nullable=True),
        sa.Column("hourly_cost_usd", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="available"),
        sa.Column(
            "provider_type", sa.String(length=32), nullable=False, server_default="simulated"
        ),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "metadata_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'")
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_gpu_resources_external_id", "gpu_resources", ["external_id"], unique=True)
    op.create_index(
        "ix_gpu_resources_provider_status",
        "gpu_resources",
        ["provider_type", "status"],
        unique=False,
    )
    op.create_index("ix_gpu_resources_model", "gpu_resources", ["gpu_model"], unique=False)

    op.create_table(
        "gpu_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("gpu_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("utilization_pct", sa.Float(), nullable=False),
        sa.Column("memory_used_mb", sa.Integer(), nullable=False),
        sa.Column("memory_available_mb", sa.Integer(), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("power_watts", sa.Float(), nullable=True),
        sa.Column("cpu_utilization_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("ram_utilization_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.ForeignKeyConstraint(["gpu_id"], ["gpu_resources.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_gpu_metrics_gpu_recorded_at", "gpu_metrics", ["gpu_id", "recorded_at"], unique=False
    )
    op.create_index("ix_gpu_metrics_recorded_at", "gpu_metrics", ["recorded_at"], unique=False)

    op.create_table(
        "workloads",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("gpu_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("framework", sa.String(length=32), nullable=False, server_default="pytorch"),
        sa.Column("model_type", sa.String(length=64), nullable=False),
        sa.Column("model_size_params_b", sa.Float(), nullable=False),
        sa.Column("dataset_size_gb", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("batch_size", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("sequence_length", sa.Integer(), nullable=True),
        sa.Column("epochs", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("precision", sa.String(length=16), nullable=False, server_default="bf16"),
        sa.Column("optimizer", sa.String(length=32), nullable=False, server_default="adamw"),
        sa.Column("training_mode", sa.String(length=32), nullable=False, server_default="training"),
        sa.Column("num_workers", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("gradient_accumulation_steps", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "gradient_checkpointing", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("trainable_fraction", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column(
            "config_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'")
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["gpu_id"], ["gpu_resources.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_workloads_project_id", "workloads", ["project_id"], unique=False)
    op.create_index("ix_workloads_gpu_id", "workloads", ["gpu_id"], unique=False)
    op.create_index(
        "ix_workloads_project_status", "workloads", ["project_id", "status"], unique=False
    )
    op.create_index(
        "ix_workloads_status_created", "workloads", ["status", "created_at"], unique=False
    )


def downgrade() -> None:
    op.drop_table("workloads")
    op.drop_table("gpu_metrics")
    op.drop_table("gpu_resources")
    op.drop_table("projects")
    op.drop_table("users")
