"""Security and behavior unit tests for the allowlisted safe execution sandbox."""

import pytest

from app.infrastructure.safe_executor import (
    ALLOWLISTED_ACTIONS,
    ActionSpec,
    EmptyArgs,
    execute_allowlisted_action,
)


async def test_arbitrary_shell_command_is_blocked() -> None:
    res = await execute_allowlisted_action(
        action_name="rm -rf /",
        raw_args={},
        approved=True,
    )
    assert res.status == "blocked"
    assert "not in the execution allowlist" in (res.error_message or "")


async def test_mutating_action_blocked_without_approval() -> None:
    res = await execute_allowlisted_action(
        action_name="simulate_restart_workload",
        raw_args={"workload_name": "train-job-1"},
        approved=False,
    )
    assert res.status == "blocked"
    assert "requires human approval" in (res.error_message or "")


async def test_argument_validation_rejects_bad_package_name() -> None:
    res = await execute_allowlisted_action(
        action_name="simulate_install_dependency",
        raw_args={"package_name": "torch; rm -rf /"},
        approved=True,
    )
    assert res.status == "blocked"
    assert "Argument validation failed" in (res.error_message or "")


async def test_read_only_and_approved_actions_succeed() -> None:
    ro = await execute_allowlisted_action(action_name="inspect_gpu_snapshot", approved=False)
    assert ro.status == "succeeded"
    assert ro.sandbox_mode == "simulated"

    mut = await execute_allowlisted_action(
        action_name="simulate_reduce_batch_size",
        raw_args={"new_batch_size": 2, "gradient_accumulation_steps": 4},
        approved=True,
    )
    assert mut.status == "succeeded"
    assert "effective_batch_size=8" in mut.output_summary


async def test_execution_timeout_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio

    async def _slow(_: object) -> str:
        await asyncio.sleep(2.0)
        return "done"

    monkeypatch.setitem(
        ALLOWLISTED_ACTIONS,
        "test_slow_action",
        ActionSpec(
            name="test_slow_action",
            risk_level="read_only",
            requires_approval=False,
            args_model=EmptyArgs,
            description="Test timeout guard",
            handler=_slow,
        ),
    )
    res = await execute_allowlisted_action(
        action_name="test_slow_action",
        approved=True,
        timeout_seconds=0.05,
    )
    assert res.status == "timed_out"
