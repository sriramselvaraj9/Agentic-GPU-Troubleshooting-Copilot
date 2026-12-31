"""Allowlisted safe execution sandbox.

CRITICAL SECURITY:
- Never executes arbitrary LLM-generated shell commands.
- Every action must be registered in ALLOWLISTED_ACTIONS with a Pydantic args model.
- Mutating/disruptive actions require human approval prior to execution.
- All runs execute inside asyncio timeouts and produce auditable results.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

RiskLevel = Literal["read_only", "low_risk_remediation", "disruptive"]


class EmptyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class InspectWorkloadArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workload_name: str = Field(min_length=1, max_length=160)


class BatchSizeArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    new_batch_size: int = Field(ge=1, le=2048)
    gradient_accumulation_steps: int = Field(default=1, ge=1, le=1024)


class WorkersArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    num_workers: int = Field(ge=1, le=64)
    pin_memory: bool = True


class DependencyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    package_name: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.\-]{0,63}$")


class PrecisionArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    precision: Literal["bf16", "fp16"] = "bf16"


@dataclass(frozen=True, slots=True)
class ActionSpec:
    name: str
    risk_level: RiskLevel
    requires_approval: bool
    args_model: type[BaseModel]
    description: str
    handler: Callable[[BaseModel], Awaitable[str]]


async def _sim_inspect_gpu(_: BaseModel) -> str:
    return "[SIMULATED DIAGNOSTIC] Captured GPU utilization, VRAM, temperature, and host metrics."


async def _sim_inspect_workload(args: BaseModel) -> str:
    assert isinstance(args, InspectWorkloadArgs)
    return f"[SIMULATED DIAGNOSTIC] Validated workload config for '{args.workload_name}'."


async def _sim_check_env(_: BaseModel) -> str:
    return "[SIMULATED DIAGNOSTIC] Verified Python runtime, CUDA availability flag, and packages."


async def _sim_batch_size(args: BaseModel) -> str:
    assert isinstance(args, BatchSizeArgs)
    eff = args.new_batch_size * args.gradient_accumulation_steps
    return (
        f"[SIMULATED RECOVERY] Updated micro-batch_size={args.new_batch_size}, "
        f"gradient_accumulation_steps={args.gradient_accumulation_steps} "
        f"(effective_batch_size={eff})."
    )


async def _sim_checkpointing(_: BaseModel) -> str:
    return "[SIMULATED RECOVERY] Enabled gradient checkpointing flag for the workload."


async def _sim_precision(args: BaseModel) -> str:
    assert isinstance(args, PrecisionArgs)
    return f"[SIMULATED RECOVERY] Switched workload precision mode to {args.precision}."


async def _sim_workers(args: BaseModel) -> str:
    assert isinstance(args, WorkersArgs)
    return (
        f"[SIMULATED RECOVERY] Set DataLoader num_workers={args.num_workers}, "
        f"pin_memory={args.pin_memory}."
    )


async def _sim_install_dep(args: BaseModel) -> str:
    assert isinstance(args, DependencyArgs)
    return (
        f"[SIMULATED RECOVERY] Queued dependency '{args.package_name}' installation "
        "in workload container build manifest."
    )


async def _sim_clear_cache(_: BaseModel) -> str:
    return "[SIMULATED RECOVERY] Issued simulated CUDA cache clearing signal."


async def _sim_restart_workload(args: BaseModel) -> str:
    assert isinstance(args, InspectWorkloadArgs)
    return f"[SIMULATED RECOVERY] Scheduled rolling restart for workload '{args.workload_name}'."


ALLOWLISTED_ACTIONS: dict[str, ActionSpec] = {
    "inspect_gpu_snapshot": ActionSpec(
        name="inspect_gpu_snapshot",
        risk_level="read_only",
        requires_approval=False,
        args_model=EmptyArgs,
        description="Read current simulated/hardware GPU telemetry snapshot.",
        handler=_sim_inspect_gpu,
    ),
    "inspect_workload_config": ActionSpec(
        name="inspect_workload_config",
        risk_level="read_only",
        requires_approval=False,
        args_model=InspectWorkloadArgs,
        description="Validate workload configuration parameters.",
        handler=_sim_inspect_workload,
    ),
    "check_python_environment": ActionSpec(
        name="check_python_environment",
        risk_level="read_only",
        requires_approval=False,
        args_model=EmptyArgs,
        description="Run safe read-only runtime environment probe.",
        handler=_sim_check_env,
    ),
    "simulate_reduce_batch_size": ActionSpec(
        name="simulate_reduce_batch_size",
        risk_level="low_risk_remediation",
        requires_approval=True,
        args_model=BatchSizeArgs,
        description="Simulate reducing micro-batch size with gradient accumulation.",
        handler=_sim_batch_size,
    ),
    "simulate_enable_gradient_checkpointing": ActionSpec(
        name="simulate_enable_gradient_checkpointing",
        risk_level="low_risk_remediation",
        requires_approval=True,
        args_model=EmptyArgs,
        description="Simulate enabling gradient checkpointing.",
        handler=_sim_checkpointing,
    ),
    "simulate_switch_precision": ActionSpec(
        name="simulate_switch_precision",
        risk_level="low_risk_remediation",
        requires_approval=True,
        args_model=PrecisionArgs,
        description="Simulate switching training precision to bf16 or fp16.",
        handler=_sim_precision,
    ),
    "simulate_increase_dataloader_workers": ActionSpec(
        name="simulate_increase_dataloader_workers",
        risk_level="low_risk_remediation",
        requires_approval=True,
        args_model=WorkersArgs,
        description="Simulate tuning DataLoader num_workers and pin_memory.",
        handler=_sim_workers,
    ),
    "simulate_clear_cuda_cache": ActionSpec(
        name="simulate_clear_cuda_cache",
        risk_level="low_risk_remediation",
        requires_approval=True,
        args_model=EmptyArgs,
        description="Simulate releasing unused cached CUDA allocator memory.",
        handler=_sim_clear_cache,
    ),
    "simulate_install_dependency": ActionSpec(
        name="simulate_install_dependency",
        risk_level="disruptive",
        requires_approval=True,
        args_model=DependencyArgs,
        description="Simulate adding a missing Python package to container manifest.",
        handler=_sim_install_dep,
    ),
    "simulate_restart_workload": ActionSpec(
        name="simulate_restart_workload",
        risk_level="disruptive",
        requires_approval=True,
        args_model=InspectWorkloadArgs,
        description="Simulate restarting a failed or stalled workload.",
        handler=_sim_restart_workload,
    ),
}


@dataclass(frozen=True, slots=True)
class SafeExecutionResult:
    action_name: str
    status: Literal["succeeded", "failed", "blocked", "timed_out"]
    validated_args: dict[str, Any]
    output_summary: str
    duration_ms: float
    sandbox_mode: str = "simulated"
    error_message: str | None = None


async def execute_allowlisted_action(
    *,
    action_name: str,
    raw_args: dict[str, Any] | None = None,
    approved: bool = False,
    timeout_seconds: float = 15.0,
) -> SafeExecutionResult:
    """Validate and execute an allowlisted action with approval and timeout guards."""
    start = time.perf_counter()
    args_dict = dict(raw_args or {})

    spec = ALLOWLISTED_ACTIONS.get(action_name)
    if spec is None:
        return SafeExecutionResult(
            action_name=action_name,
            status="blocked",
            validated_args={},
            output_summary="",
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
            error_message=f"Action '{action_name}' is not in the execution allowlist.",
        )

    if spec.requires_approval and not approved:
        return SafeExecutionResult(
            action_name=action_name,
            status="blocked",
            validated_args=args_dict,
            output_summary="",
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
            error_message=f"Action '{action_name}' ({spec.risk_level}) requires human approval.",
        )

    try:
        validated = spec.args_model.model_validate(args_dict)
    except ValidationError as exc:
        return SafeExecutionResult(
            action_name=action_name,
            status="blocked",
            validated_args=args_dict,
            output_summary="",
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
            error_message=f"Argument validation failed: {exc.errors()}",
        )

    try:
        async with asyncio.timeout(timeout_seconds):
            output = await spec.handler(validated)
        return SafeExecutionResult(
            action_name=action_name,
            status="succeeded",
            validated_args=validated.model_dump(),
            output_summary=output,
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
        )
    except TimeoutError:
        return SafeExecutionResult(
            action_name=action_name,
            status="timed_out",
            validated_args=validated.model_dump(),
            output_summary="",
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
            error_message=f"Action exceeded timeout of {timeout_seconds:.1f}s.",
        )
    except Exception as exc:
        return SafeExecutionResult(
            action_name=action_name,
            status="failed",
            validated_args=validated.model_dump(),
            output_summary="",
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
            error_message=f"{type(exc).__name__}: {exc}",
        )
