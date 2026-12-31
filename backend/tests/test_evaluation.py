"""Unit test executing the reproducible evaluation harness in mock plumbing mode."""

from pathlib import Path

from app.evaluation.eval_runner import run_evaluation


async def test_evaluation_dataset_runs_cleanly_in_mock_mode() -> None:
    root = Path(__file__).resolve().parents[2]
    dataset = root / "data" / "eval" / "incidents_dataset.json"
    docs_dir = root / "data" / "sample_docs"
    if not dataset.exists():
        dataset = Path("/data/eval/incidents_dataset.json")
        docs_dir = Path("/data/sample_docs")

    summary = await run_evaluation(dataset_path=dataset, sample_docs_dir=docs_dir)
    assert summary.mode == "mock_plumbing_only"
    assert summary.total_cases == 6
    assert summary.workflow_success_rate == 1.0
    assert summary.diagnosis_accuracy == 1.0
    assert summary.recommendation_correctness == 1.0
    assert summary.retrieval_relevance == 1.0
    assert summary.citation_attribution == 1.0
