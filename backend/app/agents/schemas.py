"""Typed Pydantic input/output schemas for all 6 agents and workflow traces."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.gpu import GPUFitSchema, VRAMEstimateSchema


class TraceEvent(BaseModel):
    step_order: int
    agent_name: str
    role: Literal["agent", "tool", "system", "result", "error"] = "agent"
    summary: str
    tool_name: str | None = None
    latency_ms: float = 0.0
    token_usage: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class WorkloadAnalysisOutput(BaseModel):
    model_type: str
    framework: str
    model_size_params_b: float
    precision: str
    batch_size: int
    effective_batch_size: int
    sequence_length: int | None = None
    gradient_checkpointing: bool
    num_workers: int
    complexity_tier: Literal["small", "medium", "large", "xlarge"]
    vram_estimate: VRAMEstimateSchema
    config_warnings: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class GPURecommendationItem(BaseModel):
    gpu_id: str
    gpu_model: str
    vram_total_gb: float
    headroom_gb: float
    estimated_vram_util_pct: float
    fit_tier: str
    hourly_cost_usd: float | None = None
    is_simulated: bool = True
    rationale: str


class GPURecommendationOutput(BaseModel):
    required_vram_gb: float
    recommendations: list[GPURecommendationItem] = Field(default_factory=list)
    best_match_gpu: str | None = None
    inventory_is_simulated: bool = True
    explanation: str


class FailureEvidence(BaseModel):
    signature: str
    line_number: int
    snippet: str


class FailureInvestigationOutput(BaseModel):
    failure_detected: bool
    failure_category: str
    likely_root_cause: str
    confidence: Literal["low", "medium", "high"]
    evidence: list[FailureEvidence] = Field(default_factory=list)
    secondary_causes: list[str] = Field(default_factory=list)
    explanation: str


class OptimizationProposal(BaseModel):
    title: str
    parameter: str
    suggested_value: str
    rationale: str
    expected_effect: str


class PerformanceOptimizationOutput(BaseModel):
    bottleneck_detected: bool
    primary_bottleneck: str
    observed_avg_gpu_util_pct: float | None = None
    observed_avg_cpu_util_pct: float | None = None
    observed_avg_mem_util_pct: float | None = None
    telemetry_is_simulated: bool = True
    proposals: list[OptimizationProposal] = Field(default_factory=list)
    explanation: str


class RAGKnowledgeOutput(BaseModel):
    query: str
    evidence_sufficient: bool
    citations: list[dict[str, Any]] = Field(default_factory=list)
    grounded_summary: str
    warning: str | None = None


class PlannedAction(BaseModel):
    action_name: str
    params: dict[str, Any] = Field(default_factory=dict)
    risk_level: Literal["read_only", "low_risk_remediation", "disruptive"]
    requires_approval: bool
    rationale: str


class ExecutionPlanOutput(BaseModel):
    actions: list[PlannedAction] = Field(default_factory=list)
    requires_human_approval: bool = False


class ExecutionStepResult(BaseModel):
    action_name: str
    status: str
    validated_args: dict[str, Any] = Field(default_factory=dict)
    output_summary: str = ""
    duration_ms: float = 0.0
    error_message: str | None = None


class ExecutionAgentOutput(BaseModel):
    results: list[ExecutionStepResult] = Field(default_factory=list)
    executed_count: int = 0
    blocked_count: int = 0


class IncidentClassificationOutput(BaseModel):
    primary_route: Literal[
        "gpu_recommendation",
        "failure_investigation",
        "performance_optimization",
        "comprehensive",
    ]
    labels: list[str] = Field(default_factory=list)
    rationale: str


class FinalReportOutput(BaseModel):
    workflow_type: str
    status: str
    summary: str
    root_cause: str | None = None
    recommended_gpu: str | None = None
    vram_estimate: VRAMEstimateSchema | None = None
    gpu_compatibility: list[GPUFitSchema] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    recommendations: list[dict[str, Any]] = Field(default_factory=list)
    approval_required: bool = False
    planned_actions: list[PlannedAction] = Field(default_factory=list)
    execution_results: list[ExecutionStepResult] = Field(default_factory=list)
    data_provenance: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
