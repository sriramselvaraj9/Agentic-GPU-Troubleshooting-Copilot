"""Dedicated deterministic tools invoked by each specialist agent."""

import re
from dataclasses import asdict
from typing import Any

from app.infrastructure.vram_estimator import (
    VRAMEstimateInput,
    assess_gpu_fit,
    estimate_vram,
)


def tool_estimate_vram(workload: dict[str, Any], safety_margin_pct: float = 20.0) -> dict[str, Any]:
    """Deterministic VRAM breakdown calculated solely in Python."""
    config = workload.get("config_json") or {}
    breakdown = estimate_vram(
        VRAMEstimateInput(
            model_size_params_b=float(workload.get("model_size_params_b", 1.0)),
            precision=str(workload.get("precision", "bf16")),
            optimizer=str(workload.get("optimizer", "adamw")),
            training_mode=str(workload.get("training_mode", "training")),
            batch_size=int(workload.get("batch_size", 8)),
            sequence_length=workload.get("sequence_length"),
            gradient_checkpointing=bool(workload.get("gradient_checkpointing", False)),
            trainable_fraction=float(workload.get("trainable_fraction", 1.0)),
            hidden_size=int(config["hidden_size"]) if config.get("hidden_size") else None,
            num_layers=int(config["num_layers"]) if config.get("num_layers") else None,
            safety_margin_pct=safety_margin_pct,
        )
    )
    return asdict(breakdown)


def tool_compare_gpus(
    inventory: list[dict[str, Any]], required_gb: float
) -> list[dict[str, Any]]:
    """Compare required VRAM against configured GPU inventory (never invents hardware)."""
    results: list[dict[str, Any]] = []
    for gpu in inventory:
        fit = assess_gpu_fit(
            gpu_id=str(gpu.get("external_id", gpu.get("id", "unknown"))),
            gpu_model=str(gpu.get("gpu_model", "Unknown GPU")),
            vram_total_mb=int(gpu.get("vram_total_mb", 0)),
            required_gb=required_gb,
        )
        results.append(
            {
                **asdict(fit),
                "hourly_cost_usd": gpu.get("hourly_cost_usd"),
                "status": gpu.get("status", "unknown"),
                "is_simulated": bool(gpu.get("is_simulated", True)),
            }
        )
    return results


_ERROR_SIGNATURES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "cuda_oom",
        "CUDA Out of Memory",
        re.compile(
            r"(CUDA out of memory|torch\.OutOfMemoryError|CUBLAS_STATUS_ALLOC_FAILED|"
            r"cudaMalloc failed)",
            re.IGNORECASE,
        ),
    ),
    (
        "missing_dependency",
        "Missing Python Dependency",
        re.compile(
            r"(ModuleNotFoundError|ImportError):\s+No module named\s+['\"]?([^'\"\s]+)", re.I
        ),
    ),
    (
        "nccl_distributed",
        "Distributed / NCCL Communication Error",
        re.compile(
            r"(NCCL|torch\.distributed|Watchdog caught collective|Address already in use|"
            r"EADDRINUSE)",
            re.IGNORECASE,
        ),
    ),
    (
        "cuda_driver_mismatch",
        "CUDA / Driver Compatibility Error",
        re.compile(
            r"(no kernel image is available|CUDA driver version is insufficient|"
            r"nvcc|unsupported GPU architecture)",
            re.IGNORECASE,
        ),
    ),
    (
        "shape_or_dtype_error",
        "Tensor Shape / Dtype Configuration Error",
        re.compile(
            r"(RuntimeError: expected scalar type|size mismatch|shape .* is invalid|"
            r"mat1 and mat2 shapes cannot be multiplied)",
            re.IGNORECASE,
        ),
    ),
)


def tool_parse_training_logs(raw_logs: str) -> list[dict[str, Any]]:
    """Scan training logs line-by-line and return matched evidence snippets."""
    matches: list[dict[str, Any]] = []
    if not raw_logs:
        return matches
    for line_no, line in enumerate(raw_logs.splitlines(), start=1):
        for code, label, pattern in _ERROR_SIGNATURES:
            if pattern.search(line):
                matches.append(
                    {
                        "code": code,
                        "signature": label,
                        "line_number": line_no,
                        "snippet": line.strip()[:300],
                    }
                )
    return matches


def tool_summarize_metrics(metrics: list[dict[str, Any]]) -> dict[str, float | None]:
    """Aggregate GPU, CPU, and VRAM utilization across telemetry snapshots."""
    if not metrics:
        return {
            "avg_gpu_util": None,
            "avg_cpu_util": None,
            "avg_mem_util": None,
        }
    gpu_utils = [float(m["utilization_pct"]) for m in metrics if "utilization_pct" in m]
    cpu_utils = [float(m["cpu_utilization_pct"]) for m in metrics if "cpu_utilization_pct" in m]
    mem_utils: list[float] = []
    for m in metrics:
        used = float(m.get("memory_used_mb", 0))
        avail = float(m.get("memory_available_mb", 0))
        total = used + avail
        if total > 0:
            mem_utils.append((used / total) * 100.0)
    return {
        "avg_gpu_util": round(sum(gpu_utils) / len(gpu_utils), 2) if gpu_utils else None,
        "avg_cpu_util": round(sum(cpu_utils) / len(cpu_utils), 2) if cpu_utils else None,
        "avg_mem_util": round(sum(mem_utils) / len(mem_utils), 2) if mem_utils else None,
    }


def tool_extract_missing_package(raw_logs: str) -> str | None:
    """Extract missing module name from ModuleNotFoundError lines if present."""
    match = re.search(
        r"(?:ModuleNotFoundError|ImportError):\s+No module named\s+['\"]?([a-zA-Z0-9_.\-]+)",
        raw_logs,
        re.IGNORECASE,
    )
    if not match:
        return None
    return match.group(1).split(".")[0]
