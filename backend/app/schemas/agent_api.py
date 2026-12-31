"""Schemas for incidents, logs, AI copilot, agent executions, and approvals."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SeverityType = Literal["low", "medium", "high", "critical"]
IncidentStatusType = Literal["open", "investigating", "resolved", "dismissed"]


class IncidentLogCreate(BaseModel):
    source: Literal["training", "system", "cuda", "upload"] = "training"
    raw_content: str = Field(min_length=1, max_length=200_000)


class IncidentLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    source: str
    raw_content: str
    log_hash: str
    line_count: int
    created_at: datetime


class IncidentCreate(BaseModel):
    project_id: uuid.UUID | None = None
    workload_id: uuid.UUID | None = None
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=5000)
    category: str = Field(default="unknown", max_length=64)
    severity: SeverityType = "medium"
    initial_log: str | None = Field(default=None, max_length=200_000)


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    workload_id: uuid.UUID | None
    title: str
    description: str
    category: str
    severity: str
    status: str
    root_cause_summary: str | None
    created_at: datetime
    updated_at: datetime


class IncidentDetailResponse(IncidentResponse):
    logs: list[IncidentLogResponse] = Field(default_factory=list)


class AgentMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent_name: str
    step_order: int
    role: str
    content_text: str
    structured_json: dict[str, Any]
    tool_name: str | None
    latency_ms: float
    token_usage: int | None
    created_at: datetime


class ExecutionApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    execution_id: uuid.UUID
    recommendation_id: uuid.UUID | None
    action_name: str
    action_params_json: dict[str, Any]
    risk_level: str
    status: str
    requested_by_id: uuid.UUID | None
    reviewed_by_id: uuid.UUID | None
    review_comment: str | None
    reviewed_at: datetime | None
    created_at: datetime


class ExecutionHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    execution_id: uuid.UUID
    approval_id: uuid.UUID | None
    actor_id: uuid.UUID | None
    action_name: str
    validated_args_json: dict[str, Any]
    sandbox_mode: str
    status: str
    output_summary: str
    duration_ms: float
    error_message: str | None
    created_at: datetime


class RecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    execution_id: uuid.UUID
    category: str
    title: str
    rationale: str
    evidence_json: list[Any]
    citations_json: list[Any]
    priority: str
    requires_approval: bool


class AgentExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    thread_id: str
    workflow_type: str
    status: str
    workload_id: uuid.UUID | None
    incident_id: uuid.UUID | None
    final_report_json: dict[str, Any] | None
    error_message: str | None
    iterations: int
    max_iterations: int
    total_latency_ms: float
    total_tokens: int | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class AgentExecutionDetailResponse(AgentExecutionResponse):
    messages: list[AgentMessageResponse] = Field(default_factory=list)
    approvals: list[ExecutionApprovalResponse] = Field(default_factory=list)
    history: list[ExecutionHistoryResponse] = Field(default_factory=list)
    recommendations: list[RecommendationResponse] = Field(default_factory=list)


class AIChatRequest(BaseModel):
    query: str = Field(min_length=2, max_length=4000)
    workload_id: uuid.UUID | None = None
    incident_id: uuid.UUID | None = None
    logs: str | None = Field(default=None, max_length=200_000)
    workload_config: dict[str, Any] | None = None


class AIWorkloadRequest(BaseModel):
    workload_id: uuid.UUID | None = None
    workload_config: dict[str, Any] | None = None
    query: str = Field(default="", max_length=2000)


class ApprovalDecisionRequest(BaseModel):
    comment: str = Field(default="", max_length=1000)
