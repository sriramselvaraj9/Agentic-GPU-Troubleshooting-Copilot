"""Shared LangGraph AgentState TypedDict."""

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    execution_id: str
    workflow_type: str
    user_query: str
    workload: dict[str, Any]
    incident: dict[str, Any] | None
    logs: str
    metrics_snapshot: list[dict[str, Any]]
    gpu_inventory: list[dict[str, Any]]

    # Orchestration controls
    is_valid_input: bool
    validation_errors: list[str]
    iteration_count: int
    max_iterations: int
    retry_count: int
    max_retries: int
    result_validation_issues: list[str]

    # Intermediate typed JSON outputs
    classification: dict[str, Any] | None
    workload_analysis: dict[str, Any] | None
    gpu_recommendation: dict[str, Any] | None
    failure_investigation: dict[str, Any] | None
    performance_optimization: dict[str, Any] | None
    rag_knowledge: dict[str, Any] | None
    execution_plan: dict[str, Any] | None

    # Approval / Execution state
    approval_status: str  # "not_required" | "pending" | "approved" | "rejected"
    execution_output: dict[str, Any] | None
    final_report: dict[str, Any] | None

    # Observability
    trace_events: list[dict[str, Any]]
    errors: list[str]
    total_tokens: int
    has_real_tokens: bool
