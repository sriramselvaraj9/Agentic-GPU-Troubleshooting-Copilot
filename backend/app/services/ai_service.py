"""Service orchestrating LangGraph runs, persistence, traces, approvals, and execution."""

import time
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import build_copilot_graph
from app.agents.nodes import execution_agent_node, final_report_node
from app.agents.state import AgentState
from app.core.config import Settings
from app.core.exceptions import AppError
from app.infrastructure.gpu_provider import GPUProvider
from app.llm.base import LLMProvider
from app.models.agent import AgentExecution, AgentMessage
from app.models.execution import ExecutionApproval, ExecutionHistory, Recommendation
from app.models.user import User
from app.rag.retriever import KnowledgeRetriever
from app.repositories.agent_repo import AgentExecutionRepository, IncidentRepository
from app.repositories.gpu_repo import GPURepository
from app.repositories.workload_repo import WorkloadRepository
from app.schemas.agent_api import (
    AgentExecutionDetailResponse,
    AgentExecutionResponse,
    AgentMessageResponse,
    ExecutionApprovalResponse,
    ExecutionHistoryResponse,
    RecommendationResponse,
)
from app.services.gpu_service import GPUService


class AIService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        llm: LLMProvider,
        gpu_provider: GPUProvider,
        retriever: KnowledgeRetriever | None,
        settings: Settings,
    ) -> None:
        self._session = session
        self._llm = llm
        self._gpu_provider = gpu_provider
        self._retriever = retriever
        self._settings = settings
        self._exec_repo = AgentExecutionRepository(session)
        self._gpu_repo = GPURepository(session)
        self._wl_repo = WorkloadRepository(session)
        self._inc_repo = IncidentRepository(session)

    async def _load_gpu_context(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        await GPUService(self._session, self._gpu_provider).ensure_inventory_synced()
        gpus, _ = await self._gpu_repo.list_all(limit=100, offset=0)
        inventory: list[dict[str, Any]] = []
        metrics: list[dict[str, Any]] = []
        for g in gpus:
            inventory.append(
                {
                    "external_id": g.external_id,
                    "gpu_model": g.gpu_model,
                    "vram_total_mb": g.vram_total_mb,
                    "hourly_cost_usd": g.hourly_cost_usd,
                    "status": g.status,
                    "is_simulated": g.is_simulated,
                }
            )
            latest = await self._gpu_repo.get_latest_metric(g.id)
            if latest is not None:
                metrics.append(
                    {
                        "gpu_id": g.external_id,
                        "utilization_pct": latest.utilization_pct,
                        "memory_used_mb": latest.memory_used_mb,
                        "memory_available_mb": latest.memory_available_mb,
                        "cpu_utilization_pct": latest.cpu_utilization_pct,
                        "ram_utilization_pct": latest.ram_utilization_pct,
                        "is_simulated": latest.is_simulated,
                    }
                )
        return inventory, metrics

    async def _workload_dict(
        self, workload_id: uuid.UUID | None, override: dict[str, Any] | None
    ) -> dict[str, Any]:
        if override:
            return dict(override)
        if workload_id is None:
            return {}
        wl = await self._wl_repo.get_by_id(workload_id)
        if wl is None:
            raise AppError(
                f"Workload '{workload_id}' not found.",
                code="workload_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return {
            "id": str(wl.id),
            "name": wl.name,
            "framework": wl.framework,
            "model_type": wl.model_type,
            "model_size_params_b": wl.model_size_params_b,
            "dataset_size_gb": wl.dataset_size_gb,
            "batch_size": wl.batch_size,
            "sequence_length": wl.sequence_length,
            "epochs": wl.epochs,
            "precision": wl.precision,
            "optimizer": wl.optimizer,
            "training_mode": wl.training_mode,
            "num_workers": wl.num_workers,
            "gradient_accumulation_steps": wl.gradient_accumulation_steps,
            "gradient_checkpointing": wl.gradient_checkpointing,
            "trainable_fraction": wl.trainable_fraction,
            "config_json": wl.config_json,
        }

    async def run_workflow(
        self,
        *,
        workflow_type: str,
        user_query: str,
        current_user: User,
        workload_id: uuid.UUID | None = None,
        incident_id: uuid.UUID | None = None,
        logs: str | None = None,
        workload_config: dict[str, Any] | None = None,
    ) -> AgentExecutionDetailResponse:
        now = datetime.now(UTC)
        start = time.perf_counter()

        wl_data = await self._workload_dict(workload_id, workload_config)
        incident_data: dict[str, Any] | None = None
        combined_logs = logs or ""
        if incident_id is not None:
            inc = await self._inc_repo.get_by_id(incident_id)
            if inc is None:
                raise AppError(
                    f"Incident '{incident_id}' not found.",
                    code="incident_not_found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            inc_logs = await self._inc_repo.get_logs(inc.id)
            if inc_logs:
                combined_logs = "\n".join(
                    [combined_logs, *(log.raw_content for log in inc_logs)]
                ).strip()
            if not wl_data and inc.workload_id is not None:
                wl_data = await self._workload_dict(inc.workload_id, None)
                workload_id = inc.workload_id
            incident_data = {
                "id": str(inc.id),
                "title": inc.title,
                "description": inc.description,
                "severity": inc.severity,
            }

        inventory, metrics = await self._load_gpu_context()

        execution = AgentExecution(
            thread_id=f"exec-{uuid.uuid4().hex}",
            workflow_type=workflow_type,
            status="running",
            triggered_by_id=current_user.id,
            workload_id=workload_id,
            incident_id=incident_id,
            input_json={
                "user_query": user_query,
                "workflow_type": workflow_type,
                "has_logs": bool(combined_logs),
                "has_workload": bool(wl_data),
            },
            max_iterations=self._settings.agent_max_iterations,
            started_at=now,
        )
        await self._exec_repo.create(execution)

        initial_state: AgentState = {
            "execution_id": str(execution.id),
            "workflow_type": workflow_type,
            "user_query": user_query,
            "workload": wl_data,
            "incident": incident_data,
            "logs": combined_logs,
            "metrics_snapshot": metrics,
            "gpu_inventory": inventory,
            "is_valid_input": True,
            "validation_errors": [],
            "iteration_count": 0,
            "max_iterations": self._settings.agent_max_iterations,
            "retry_count": 0,
            "max_retries": self._settings.agent_max_retries,
            "trace_events": [],
            "errors": [],
            "total_tokens": 0,
            "has_real_tokens": False,
        }

        graph = build_copilot_graph(
            llm=self._llm,
            retriever=self._retriever,
            safety_margin_pct=self._settings.default_vram_safety_margin_pct,
            execution_timeout_seconds=self._settings.execution_command_timeout_seconds,
        )
        final_state = await graph.ainvoke(initial_state)
        total_ms = round((time.perf_counter() - start) * 1000, 2)

        report = final_state.get("final_report") or {}
        exec_status = str(report.get("status", "completed"))
        execution.status = exec_status
        execution.state_json = dict(final_state)
        execution.final_report_json = report
        execution.iterations = int(final_state.get("iteration_count", 0))
        execution.total_latency_ms = total_ms
        execution.total_tokens = (
            int(final_state.get("total_tokens", 0)) if final_state.get("has_real_tokens") else None
        )
        execution.error_message = (
            "; ".join(final_state.get("errors") or []) if final_state.get("errors") else None
        )
        execution.completed_at = datetime.now(UTC) if exec_status != "awaiting_approval" else None

        # Persist per-step trace messages
        trace_ts = datetime.now(UTC)
        messages = [
            AgentMessage(
                execution_id=execution.id,
                agent_name=ev["agent_name"],
                step_order=int(ev["step_order"]),
                role=str(ev.get("role", "agent")),
                content_text=str(ev.get("summary", "")),
                structured_json=dict(ev.get("payload") or {}),
                tool_name=ev.get("tool_name"),
                latency_ms=float(ev.get("latency_ms", 0.0)),
                token_usage=ev.get("token_usage"),
                created_at=trace_ts,
            )
            for ev in (final_state.get("trace_events") or [])
        ]
        if messages:
            await self._exec_repo.add_messages(messages)

        # Persist recommendations
        recs = [
            Recommendation(
                execution_id=execution.id,
                workload_id=workload_id,
                incident_id=incident_id,
                category=str(r.get("category", "performance")),
                title=str(r.get("title", "Recommendation"))[:200],
                rationale=str(r.get("rationale", "")),
                evidence_json=list(r.get("evidence") or []),
                citations_json=list(report.get("citations") or []),
                priority=str(r.get("priority", "medium")),
                requires_approval=bool(r.get("requires_approval", False)),
            )
            for r in (report.get("recommendations") or [])
        ]
        if recs:
            await self._exec_repo.add_recommendations(recs)

        # Persist approval gates if awaiting human approval
        approvals_to_add = [
            ExecutionApproval(
                execution_id=execution.id,
                action_name=str(act["action_name"]),
                action_params_json=dict(act.get("params") or {}),
                risk_level=str(act.get("risk_level", "low_risk_remediation")),
                status="pending",
                requested_by_id=current_user.id,
            )
            for act in (report.get("planned_actions") or [])
            if act.get("requires_approval")
        ]
        if approvals_to_add:
            await self._exec_repo.add_approvals(approvals_to_add)

        # Persist execution history for any actions executed directly (read-only)
        history_entries = [
            ExecutionHistory(
                execution_id=execution.id,
                actor_id=current_user.id,
                action_name=str(res["action_name"]),
                validated_args_json=dict(res.get("validated_args") or {}),
                sandbox_mode="simulated",
                status=str(res.get("status", "succeeded")),
                output_summary=str(res.get("output_summary", "")),
                duration_ms=float(res.get("duration_ms", 0.0)),
                error_message=res.get("error_message"),
            )
            for res in (report.get("execution_results") or [])
        ]
        if history_entries:
            await self._exec_repo.add_history(history_entries)

        # Update incident root cause if linked
        if incident_id is not None and report.get("root_cause"):
            inc = await self._inc_repo.get_by_id(incident_id)
            if inc is not None:
                inc.root_cause_summary = str(report["root_cause"])
                inc.status = "investigating"
                fi = final_state.get("failure_investigation") or {}
                if fi.get("failure_category"):
                    inc.category = str(fi["failure_category"])

        await self._session.commit()
        return await self.get_execution_detail(execution.id)

    async def get_execution_detail(self, execution_id: uuid.UUID) -> AgentExecutionDetailResponse:
        execution = await self._exec_repo.get_by_id(execution_id)
        if execution is None:
            raise AppError(
                f"Execution '{execution_id}' not found.",
                code="execution_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        messages = await self._exec_repo.get_messages(execution.id)
        approvals = await self._exec_repo.get_approvals(execution.id)
        history = await self._exec_repo.get_history(execution.id)
        recs = await self._exec_repo.get_recommendations(execution.id)
        base = AgentExecutionResponse.model_validate(execution)
        return AgentExecutionDetailResponse(
            **base.model_dump(),
            messages=[AgentMessageResponse.model_validate(m) for m in messages],
            approvals=[ExecutionApprovalResponse.model_validate(a) for a in approvals],
            history=[ExecutionHistoryResponse.model_validate(h) for h in history],
            recommendations=[RecommendationResponse.model_validate(r) for r in recs],
        )

    async def list_executions(
        self, *, status_filter: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[AgentExecutionResponse], int]:
        rows, total = await self._exec_repo.list_executions(
            status=status_filter, limit=limit, offset=offset
        )
        return [AgentExecutionResponse.model_validate(r) for r in rows], total

    async def list_pending_approvals(self) -> list[ExecutionApprovalResponse]:
        rows = await self._exec_repo.list_pending_approvals()
        return [ExecutionApprovalResponse.model_validate(r) for r in rows]

    async def decide_execution(
        self,
        *,
        execution_id: uuid.UUID,
        approved: bool,
        reviewer: User,
        comment: str = "",
    ) -> AgentExecutionDetailResponse:
        execution = await self._exec_repo.get_by_id(execution_id)
        if execution is None:
            raise AppError(
                f"Execution '{execution_id}' not found.",
                code="execution_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if execution.status != "awaiting_approval":
            raise AppError(
                f"Execution is in status '{execution.status}', not 'awaiting_approval'.",
                code="invalid_execution_state",
                status_code=status.HTTP_409_CONFLICT,
            )

        now = datetime.now(UTC)
        approvals = await self._exec_repo.get_approvals(execution.id)
        for apr in approvals:
            if apr.status == "pending":
                apr.status = "approved" if approved else "rejected"
                apr.reviewed_by_id = reviewer.id
                apr.review_comment = comment
                apr.reviewed_at = now

        state: AgentState = dict(execution.state_json or {})  # type: ignore[assignment]
        state["approval_status"] = "approved" if approved else "rejected"
        prev_len = len(state.get("trace_events") or [])

        if approved:
            exec_delta = await execution_agent_node(
                state,
                timeout_seconds=self._settings.execution_command_timeout_seconds,
            )
            state.update(exec_delta)
            approval_map = {a.action_name: a.id for a in approvals}
            eo = exec_delta.get("execution_output") or {}
            hist_entries = [
                ExecutionHistory(
                    execution_id=execution.id,
                    approval_id=approval_map.get(r["action_name"]),
                    actor_id=reviewer.id,
                    action_name=str(r["action_name"]),
                    validated_args_json=dict(r.get("validated_args") or {}),
                    sandbox_mode="simulated",
                    status=str(r.get("status", "succeeded")),
                    output_summary=str(r.get("output_summary", "")),
                    duration_ms=float(r.get("duration_ms", 0.0)),
                    error_message=r.get("error_message"),
                )
                for r in (eo.get("results") or [])
            ]
            if hist_entries:
                await self._exec_repo.add_history(hist_entries)

        report_delta = final_report_node(state)
        state.update(report_delta)

        new_events = (state.get("trace_events") or [])[prev_len:]
        if new_events:
            await self._exec_repo.add_messages(
                [
                    AgentMessage(
                        execution_id=execution.id,
                        agent_name=ev["agent_name"],
                        step_order=int(ev["step_order"]),
                        role=str(ev.get("role", "agent")),
                        content_text=str(ev.get("summary", "")),
                        structured_json=dict(ev.get("payload") or {}),
                        tool_name=ev.get("tool_name"),
                        latency_ms=float(ev.get("latency_ms", 0.0)),
                        token_usage=ev.get("token_usage"),
                        created_at=now,
                    )
                    for ev in new_events
                ]
            )

        execution.state_json = dict(state)
        execution.final_report_json = state.get("final_report")
        execution.status = "completed" if approved else "rejected"
        execution.iterations = int(state.get("iteration_count", execution.iterations))
        execution.completed_at = now
        await self._session.commit()
        return await self.get_execution_detail(execution.id)
