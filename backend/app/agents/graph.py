"""LangGraph StateGraph assembly for GPU Copilot multi-agent orchestration."""

from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents.nodes import (
    execution_agent_node,
    execution_plan_node,
    failure_investigation_node,
    final_report_node,
    gpu_recommendation_node,
    incident_classification_node,
    input_validation_node,
    performance_optimization_node,
    rag_knowledge_node,
    result_validation_node,
    workload_analyzer_node,
)
from app.agents.state import AgentState
from app.llm.base import LLMProvider
from app.rag.retriever import KnowledgeRetriever


def build_copilot_graph(
    *,
    llm: LLMProvider,
    retriever: KnowledgeRetriever | None = None,
    safety_margin_pct: float = 20.0,
    execution_timeout_seconds: float = 15.0,
):
    """Compile the multi-agent LangGraph StateGraph with conditional routing & approval gate."""

    async def _gpu_node(state: AgentState) -> dict[str, Any]:
        return await gpu_recommendation_node(state, llm=llm)

    async def _failure_node(state: AgentState) -> dict[str, Any]:
        return await failure_investigation_node(state, llm=llm)

    async def _perf_node(state: AgentState) -> dict[str, Any]:
        return await performance_optimization_node(state, llm=llm)

    async def _rag_node(state: AgentState) -> dict[str, Any]:
        return await rag_knowledge_node(state, retriever=retriever)

    async def _comprehensive_node(state: AgentState) -> dict[str, Any]:
        """Run GPU sizing, failure investigation, and optimization over shared state."""
        merged: dict[str, Any] = {}
        current = dict(state)
        for fn in (_gpu_node, _failure_node, _perf_node):
            delta = await fn(current)  # type: ignore[arg-type]
            current.update(delta)
            merged.update(delta)
        return merged

    def _workload_node(state: AgentState) -> dict[str, Any]:
        return workload_analyzer_node(state, safety_margin_pct=safety_margin_pct)

    async def _exec_node(state: AgentState) -> dict[str, Any]:
        return await execution_agent_node(state, timeout_seconds=execution_timeout_seconds)

    def _route_after_validation(state: AgentState) -> str:
        return "workload_analyzer" if state.get("is_valid_input") else "final_report"

    def _route_after_classification(state: AgentState) -> str:
        route = (state.get("classification") or {}).get("primary_route", "comprehensive")
        if route in {
            "gpu_recommendation",
            "failure_investigation",
            "performance_optimization",
            "comprehensive",
        }:
            return route
        return "comprehensive"

    def _route_after_plan(state: AgentState) -> str:
        if state.get("approval_status") == "pending":
            return "final_report"  # Pause workflow until human approves/rejects via API
        return "execution_agent"

    graph = StateGraph(AgentState)
    graph.add_node("input_validation", input_validation_node)
    graph.add_node("workload_analyzer", _workload_node)
    graph.add_node("incident_classification", incident_classification_node)
    graph.add_node("gpu_recommendation", _gpu_node)
    graph.add_node("failure_investigation", _failure_node)
    graph.add_node("performance_optimization", _perf_node)
    graph.add_node("comprehensive", _comprehensive_node)
    graph.add_node("rag_knowledge", _rag_node)
    graph.add_node("result_validation", result_validation_node)
    graph.add_node("execution_plan", execution_plan_node)
    graph.add_node("execution_agent", _exec_node)
    graph.add_node("final_report", final_report_node)

    graph.add_edge(START, "input_validation")
    graph.add_conditional_edges(
        "input_validation",
        _route_after_validation,
        {"workload_analyzer": "workload_analyzer", "final_report": "final_report"},
    )
    graph.add_edge("workload_analyzer", "incident_classification")
    graph.add_conditional_edges(
        "incident_classification",
        _route_after_classification,
        {
            "gpu_recommendation": "gpu_recommendation",
            "failure_investigation": "failure_investigation",
            "performance_optimization": "performance_optimization",
            "comprehensive": "comprehensive",
        },
    )
    graph.add_edge("gpu_recommendation", "rag_knowledge")
    graph.add_edge("failure_investigation", "rag_knowledge")
    graph.add_edge("performance_optimization", "rag_knowledge")
    graph.add_edge("comprehensive", "rag_knowledge")
    graph.add_edge("rag_knowledge", "result_validation")
    graph.add_edge("result_validation", "execution_plan")
    graph.add_conditional_edges(
        "execution_plan",
        _route_after_plan,
        {"execution_agent": "execution_agent", "final_report": "final_report"},
    )
    graph.add_edge("execution_agent", "final_report")
    graph.add_edge("final_report", END)

    return graph.compile()
