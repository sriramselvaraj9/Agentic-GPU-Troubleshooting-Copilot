"""Unit tests for the LangGraph multi-agent orchestration workflow."""

from app.agents.graph import build_copilot_graph
from app.infrastructure.simulated_gpu import SimulatedGPUProvider
from app.llm.mock_provider import MockLLMProvider


def _sample_inventory() -> list[dict]:
    provider = SimulatedGPUProvider(seed=42, gpu_count=6)
    return [
        {
            "external_id": item.external_id,
            "gpu_model": item.gpu_model,
            "vram_total_mb": item.vram_total_mb,
            "hourly_cost_usd": item.hourly_cost_usd,
            "status": item.status,
            "is_simulated": item.is_simulated,
        }
        for item in provider.get_gpu_inventory()
    ]


async def test_graph_invalid_input_short_circuits() -> None:
    graph = build_copilot_graph(llm=MockLLMProvider(), retriever=None)
    result = await graph.ainvoke(
        {
            "workflow_type": "chat",
            "user_query": "",
            "workload": {},
            "logs": "",
            "gpu_inventory": _sample_inventory(),
            "metrics_snapshot": [],
            "iteration_count": 0,
            "max_iterations": 12,
            "trace_events": [],
            "errors": [],
        }
    )
    assert result["is_valid_input"] is False
    assert result["final_report"]["status"] == "failed"


async def test_graph_cuda_oom_routes_and_pauses_for_approval() -> None:
    graph = build_copilot_graph(llm=MockLLMProvider(), retriever=None)
    result = await graph.ainvoke(
        {
            "workflow_type": "investigate_incident",
            "user_query": "Why did training crash?",
            "workload": {
                "model_type": "llm",
                "framework": "pytorch",
                "model_size_params_b": 7.0,
                "batch_size": 8,
                "sequence_length": 2048,
                "precision": "fp32",
                "gradient_accumulation_steps": 1,
                "gradient_checkpointing": False,
                "num_workers": 4,
            },
            "logs": "torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.40 GiB.",
            "gpu_inventory": _sample_inventory(),
            "metrics_snapshot": [],
            "iteration_count": 0,
            "max_iterations": 12,
            "trace_events": [],
            "errors": [],
        }
    )
    assert result["classification"]["primary_route"] == "failure_investigation"
    assert result["failure_investigation"]["failure_category"] == "cuda_oom"
    assert result["approval_status"] == "pending"
    assert result["final_report"]["status"] == "awaiting_approval"
    assert any(a["requires_approval"] for a in result["execution_plan"]["actions"])


async def test_graph_gpu_recommendation_uses_deterministic_math() -> None:
    graph = build_copilot_graph(llm=MockLLMProvider(), retriever=None)
    result = await graph.ainvoke(
        {
            "workflow_type": "recommend_gpu",
            "user_query": "Which GPU fits my 1B model?",
            "workload": {
                "model_type": "llm",
                "framework": "pytorch",
                "model_size_params_b": 1.0,
                "batch_size": 1,
                "sequence_length": 512,
                "precision": "bf16",
                "training_mode": "inference",
            },
            "logs": "",
            "gpu_inventory": _sample_inventory(),
            "metrics_snapshot": [],
            "iteration_count": 0,
            "max_iterations": 12,
            "trace_events": [],
            "errors": [],
        }
    )
    assert result["classification"]["primary_route"] == "gpu_recommendation"
    rec = result["gpu_recommendation"]
    wa = result["workload_analysis"]
    assert rec["required_vram_gb"] == wa["vram_estimate"]["total_required_gb"]
    assert rec["best_match_gpu"] is not None
    assert rec["inventory_is_simulated"] is True
    assert result["final_report"]["status"] == "completed"


async def test_graph_missing_dependency_extracts_package_and_requests_approval() -> None:
    graph = build_copilot_graph(llm=MockLLMProvider(), retriever=None)
    result = await graph.ainvoke(
        {
            "workflow_type": "investigate_incident",
            "user_query": "Training container failed on import",
            "workload": {"model_type": "llm", "model_size_params_b": 1.0},
            "logs": "ModuleNotFoundError: No module named 'flash_attn'",
            "gpu_inventory": _sample_inventory(),
            "metrics_snapshot": [],
            "iteration_count": 0,
            "max_iterations": 12,
            "trace_events": [],
            "errors": [],
        }
    )
    assert result["failure_investigation"]["failure_category"] == "missing_dependency"
    assert "flash_attn" in result["failure_investigation"]["likely_root_cause"]
    actions = result["execution_plan"]["actions"]
    assert any(
        a["action_name"] == "simulate_install_dependency"
        and a["params"]["package_name"] == "flash_attn"
        for a in actions
    )


async def test_graph_performance_optimization_detects_low_utilization() -> None:
    graph = build_copilot_graph(llm=MockLLMProvider(), retriever=None)
    result = await graph.ainvoke(
        {
            "workflow_type": "optimize_workload",
            "user_query": "Low utilization and slow training",
            "workload": {
                "model_type": "vision",
                "model_size_params_b": 0.3,
                "precision": "fp32",
                "num_workers": 0,
                "batch_size": 16,
            },
            "logs": "",
            "gpu_inventory": _sample_inventory(),
            "metrics_snapshot": [
                {
                    "utilization_pct": 18.0,
                    "memory_used_mb": 4000,
                    "memory_available_mb": 20000,
                    "cpu_utilization_pct": 92.0,
                    "ram_utilization_pct": 60.0,
                    "is_simulated": True,
                }
            ],
            "iteration_count": 0,
            "max_iterations": 12,
            "trace_events": [],
            "errors": [],
        }
    )
    po = result["performance_optimization"]
    assert po["primary_bottleneck"] == "data_loading_or_cpu_starvation"
    assert len(po["proposals"]) >= 2


async def test_graph_routes_gpu_utilization_question_to_optimization() -> None:
    graph = build_copilot_graph(llm=MockLLMProvider(), retriever=None)
    result = await graph.ainvoke(
        {
            "workflow_type": "chat",
            "user_query": "Why is GPU utilization low?",
            "workload": {
                "model_type": "vision",
                "model_size_params_b": 0.3,
                "precision": "fp32",
                "num_workers": 0,
            },
            "logs": "",
            "gpu_inventory": _sample_inventory(),
            "metrics_snapshot": [],
            "iteration_count": 0,
            "max_iterations": 12,
            "trace_events": [],
            "errors": [],
        }
    )
    assert result["classification"]["primary_route"] == "performance_optimization"
    assert result["performance_optimization"]["primary_bottleneck"] == (
        "data_loading_or_cpu_starvation"
    )
    assert result["final_report"]["status"] == "awaiting_approval"
