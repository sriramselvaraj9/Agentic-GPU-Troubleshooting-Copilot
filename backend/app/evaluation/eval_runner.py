"""Evaluation runner for GPU Copilot (honestly tags mock vs real-model runs)."""

import asyncio
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from qdrant_client import AsyncQdrantClient

from app.agents.graph import build_copilot_graph
from app.infrastructure.simulated_gpu import SimulatedGPUProvider
from app.llm.base import LLMProvider
from app.llm.mock_provider import MockLLMProvider
from app.rag.chunker import chunk_text
from app.rag.embeddings import TokenHashEmbedder
from app.rag.retriever import KnowledgeRetriever
from app.rag.vector_store import KnowledgeVectorStore


@dataclass(frozen=True, slots=True)
class EvalSummary:
    mode: str
    note: str
    total_cases: int
    diagnosis_accuracy: float
    diagnosis_cases: int
    recommendation_correctness: float
    recommendation_cases: int
    retrieval_relevance: float
    retrieval_cases: int
    citation_attribution: float
    workflow_success_rate: float
    details: list[dict[str, Any]]


def _sample_inventory() -> list[dict[str, Any]]:
    provider = SimulatedGPUProvider(seed=42, gpu_count=6)
    return [
        {
            "external_id": item.external_id,
            "gpu_model": item.gpu_model,
            "vram_total_mb": item.vram_total_mb,
            "hourly_cost_usd": item.hourly_cost_usd,
            "status": item.status,
            "is_simulated": True,
        }
        for item in provider.get_gpu_inventory()
    ]


async def _index_sample_docs(docs_dir: Path) -> tuple[AsyncQdrantClient, KnowledgeRetriever]:
    embedder = TokenHashEmbedder(dim=384)
    client = AsyncQdrantClient(location=":memory:")
    store = KnowledgeVectorStore(client, "eval_knowledge", embedder.dimension)
    for md_path in sorted(docs_dir.glob("*.md")):
        title = md_path.stem.replace("_", " ").title()
        text = md_path.read_text(encoding="utf-8")
        chunks = chunk_text(text, chunk_size=700, chunk_overlap=120)
        vecs = embedder.embed_texts([f"{title}\n{c.text}" for c in chunks])
        payloads = [
            {
                "document_id": md_path.stem,
                "title": title,
                "filename": md_path.name,
                "chunk_index": c.index,
                "text": c.text,
                "is_sample": True,
                "injection_suspected": False,
            }
            for c in chunks
        ]
        await store.upsert_chunks(document_id=md_path.stem, vectors=vecs, payloads=payloads)
    return client, KnowledgeRetriever(store, embedder, min_relevance_score=0.18)


async def run_evaluation(
    *,
    dataset_path: Path,
    sample_docs_dir: Path,
    llm: LLMProvider | None = None,
) -> EvalSummary:
    active_llm = llm or MockLLMProvider()
    is_mock = active_llm.provider_name == "mock"
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    inventory = _sample_inventory()

    qdrant_client, retriever = await _index_sample_docs(sample_docs_dir)
    try:
        graph = build_copilot_graph(llm=active_llm, retriever=retriever)

        diag_ok = diag_total = 0
        rec_ok = rec_total = 0
        ret_ok = ret_total = 0
        cit_ok = 0
        wf_ok = 0
        details: list[dict[str, Any]] = []

        for case in cases:
            state = await graph.ainvoke(
                {
                    "workflow_type": case["workflow_type"],
                    "user_query": case["user_query"],
                    "workload": case.get("workload") or {},
                    "logs": case.get("logs") or "",
                    "metrics_snapshot": case.get("metrics") or [],
                    "gpu_inventory": inventory,
                    "iteration_count": 0,
                    "max_iterations": 12,
                    "trace_events": [],
                    "errors": [],
                }
            )
            report = state.get("final_report") or {}
            status_match = report.get("status") == case["expected_status"]
            if status_match:
                wf_ok += 1

            case_detail: dict[str, Any] = {
                "id": case["id"],
                "expected_status": case["expected_status"],
                "actual_status": report.get("status"),
                "status_match": status_match,
            }

            if "expected_failure_category" in case:
                diag_total += 1
                actual_cat = (state.get("failure_investigation") or {}).get("failure_category")
                ok = actual_cat == case["expected_failure_category"]
                if ok:
                    diag_ok += 1
                case_detail["diagnosis_match"] = ok

            if "expected_bottleneck" in case:
                diag_total += 1
                actual_bn = (state.get("performance_optimization") or {}).get("primary_bottleneck")
                ok = actual_bn == case["expected_bottleneck"]
                if ok:
                    diag_ok += 1
                case_detail["bottleneck_match"] = ok

            if "expected_gpu_fits" in case:
                rec_total += 1
                has_gpu = bool((state.get("gpu_recommendation") or {}).get("best_match_gpu"))
                ok = has_gpu == case["expected_gpu_fits"]
                if ok:
                    rec_ok += 1
                case_detail["gpu_rec_match"] = ok

            if "expected_rag_query" in case:
                ret_total += 1
                retrieval = await retriever.retrieve(case["expected_rag_query"], top_k=3)
                if case["expect_evidence"]:
                    kws = case.get("expected_doc_keywords") or [case["expected_doc_keyword"]]
                    kws_lower = [k.lower() for k in kws]
                    matched = retrieval.evidence_sufficient and any(
                        any(
                            kw in c.filename.lower() or kw in c.document_id.lower()
                            for kw in kws_lower
                        )
                        for c in retrieval.citations
                    )
                    if matched:
                        ret_ok += 1
                    if all(bool(c.document_id and c.filename) for c in retrieval.citations):
                        cit_ok += 1
                else:
                    matched = not retrieval.evidence_sufficient
                    if matched:
                        ret_ok += 1
                        cit_ok += 1
                case_detail["retrieval_match"] = matched

            details.append(case_detail)

        n = len(cases)
        return EvalSummary(
            mode="mock_plumbing_only" if is_mock else f"live:{active_llm.provider_name}",
            note=(
                "Evaluated with MockLLMProvider + TokenHashEmbedder. "
                "Measures deterministic routing, log parsing, VRAM sizing, and RAG plumbing only — "
                "NOT real LLM reasoning quality."
                if is_mock
                else f"Evaluated with live provider '{active_llm.provider_name}'."
            ),
            total_cases=n,
            diagnosis_accuracy=round(diag_ok / diag_total, 3) if diag_total else 0.0,
            diagnosis_cases=diag_total,
            recommendation_correctness=round(rec_ok / rec_total, 3) if rec_total else 0.0,
            recommendation_cases=rec_total,
            retrieval_relevance=round(ret_ok / ret_total, 3) if ret_total else 0.0,
            retrieval_cases=ret_total,
            citation_attribution=round(cit_ok / ret_total, 3) if ret_total else 0.0,
            workflow_success_rate=round(wf_ok / n, 3) if n else 0.0,
            details=details,
        )
    finally:
        await qdrant_client.close()


def main() -> None:
    root = Path(__file__).resolve().parents[3]
    dataset = root / "data" / "eval" / "incidents_dataset.json"
    docs_dir = root / "data" / "sample_docs"
    if not dataset.exists():
        # Container mount path
        dataset = Path("/data/eval/incidents_dataset.json")
        docs_dir = Path("/data/sample_docs")
    summary = asyncio.run(run_evaluation(dataset_path=dataset, sample_docs_dir=docs_dir))
    print(json.dumps(asdict(summary), indent=2))


if __name__ == "__main__":
    main()
