# Multi-Agent LangGraph Workflow

## Graph Nodes
1. `input_validation` — Rejects empty query/workload/logs or invalid parameter counts; short-circuits cleanly to `final_report`.
2. `workload_analyzer` — Calls deterministic `tool_estimate_vram` and validates training configuration.
3. `incident_classification` — Routes conditionally to `gpu_recommendation`, `failure_investigation`, `performance_optimization`, or `comprehensive`.
4. `gpu_recommendation` — Calls `tool_compare_gpus` against configured inventory (zero invented specs); LLM only explains the deterministic comparison.
5. `failure_investigation` — Scans logs line-by-line via `tool_parse_training_logs` (`cuda_oom`, `missing_dependency`, `nccl_distributed`, `cuda_driver_mismatch`, `shape_or_dtype_error`) and captures line evidence.
6. `performance_optimization` — Summarizes telemetry via `tool_summarize_metrics` and flags DataLoader starvation, FP32 waste, or VRAM pressure.
7. `rag_knowledge` — Queries Qdrant for supporting chunks above `RAG_MIN_RELEVANCE_SCORE` and returns `evidence_sufficient` + citations.
8. `result_validation` — Verifies specialist outputs exist and checks `iteration_count < max_iterations`.
9. `execution_plan` — Maps findings onto typed, allowlisted actions with risk tiers (`read_only`, `low_risk_remediation`, `disruptive`).
10. **Human Approval Gate** — Pauses with `status="awaiting_approval"` if any action requires approval. Resumes via `POST /api/v1/executions/{id}/approve` or `/reject`.
11. `execution_agent` — Executes approved/read-only allowlisted actions inside `asyncio.timeout` guards.
12. `final_report` — Emits structured `FinalReportOutput` including data provenance flags.

## Observability
Every transition persists an `agent_messages` row containing `step_order`, `agent_name`, `role`, `tool_name`, `latency_ms`, `token_usage` (`null` in mock mode), and structured payload.
