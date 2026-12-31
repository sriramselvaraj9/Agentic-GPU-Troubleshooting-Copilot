"""Idempotent seed script populating demo users, GPUs, workloads, incidents, and sample docs."""

import asyncio
import os
from pathlib import Path

from app.core.config import get_settings
from app.core.database import dispose_engine, get_session_factory
from app.core.qdrant_client import close_qdrant_client, get_qdrant_client
from app.core.security import hash_password
from app.infrastructure.factory import get_gpu_provider
from app.models.user import UserRole
from app.models.workload import Workload
from app.rag.embeddings import get_embedding_provider
from app.rag.vector_store import KnowledgeVectorStore
from app.repositories.user_repo import UserRepository
from app.repositories.workload_repo import WorkloadRepository
from app.schemas.agent_api import IncidentCreate
from app.services.gpu_service import GPUService
from app.services.incident_service import IncidentService
from app.services.knowledge_service import KnowledgeService

DEMO_PASSWORD = os.getenv("SEED_DEMO_PASSWORD", "DemoPass123!")


def _resolve_data_dir() -> Path:
    container_path = Path("/data")
    if container_path.exists():
        return container_path
    return Path(__file__).resolve().parents[3] / "data"


async def seed_all() -> None:
    settings = get_settings()
    data_dir = _resolve_data_dir()
    gpu_provider = get_gpu_provider(settings)
    embedder = get_embedding_provider(settings)
    qdrant = get_qdrant_client(settings)
    store = KnowledgeVectorStore(qdrant, settings.qdrant_collection, embedder.dimension)

    try:
        async with get_session_factory(settings)() as session:
            users = UserRepository(session)
            seeded_users = {}
            for email, full_name, role in (
                ("admin@gpucopilot.dev", "GPU Admin", UserRole.ADMIN.value),
                ("engineer@gpucopilot.dev", "ML Engineer", UserRole.ENGINEER.value),
                ("viewer@gpucopilot.dev", "Infra Viewer", UserRole.VIEWER.value),
            ):
                user = await users.get_by_email(email)
                if user is None:
                    user = await users.create(
                        email=email,
                        full_name=full_name,
                        password_hash=hash_password(DEMO_PASSWORD),
                        role=role,
                    )
                    await users.get_or_create_default_project(user)
                    print(f"Created user: {email} ({role})")
                seeded_users[role] = user
            await session.commit()

            engineer = seeded_users[UserRole.ENGINEER.value]
            project = await users.get_or_create_default_project(engineer)

            # Sync simulated GPU inventory + sample telemetry
            gpu_service = GPUService(session, gpu_provider)
            await gpu_service.ensure_inventory_synced()
            gpus, _ = await gpu_service.list_gpus(limit=20, offset=0)
            for g in gpus:
                await gpu_service.get_gpu_metrics(g.id, limit=10, sample_new=True)
            print(f"Synced {len(gpus)} simulated GPUs with telemetry.")

            # Seed sample workloads if none exist
            wl_repo = WorkloadRepository(session)
            existing_wls, total_wls = await wl_repo.list_workloads(limit=10)
            if total_wls == 0:
                samples = [
                    Workload(
                        project_id=project.id,
                        name="llama-7b-sft-demo",
                        framework="pytorch",
                        model_type="llm",
                        model_size_params_b=7.0,
                        dataset_size_gb=12.5,
                        batch_size=8,
                        sequence_length=2048,
                        epochs=3,
                        precision="fp32",
                        optimizer="adamw",
                        num_workers=4,
                        gradient_checkpointing=False,
                        status="failed",
                    ),
                    Workload(
                        project_id=project.id,
                        name="resnet50-imagenet-demo",
                        framework="pytorch",
                        model_type="vision",
                        model_size_params_b=0.025,
                        dataset_size_gb=145.0,
                        batch_size=64,
                        sequence_length=0,
                        epochs=10,
                        precision="fp32",
                        optimizer="sgd_momentum",
                        num_workers=0,
                        status="running",
                    ),
                    Workload(
                        project_id=project.id,
                        name="mistral-3b-lora-demo",
                        framework="pytorch",
                        model_type="llm",
                        model_size_params_b=3.0,
                        dataset_size_gb=4.2,
                        batch_size=4,
                        sequence_length=2048,
                        epochs=2,
                        precision="bf16",
                        optimizer="adamw",
                        num_workers=4,
                        gradient_checkpointing=True,
                        trainable_fraction=0.02,
                        status="completed",
                    ),
                ]
                for wl in samples:
                    await wl_repo.create(wl)
                await session.commit()
                print(f"Created {len(samples)} sample workloads.")
            else:
                print(f"Skipped workloads ({len(existing_wls)} already exist).")

            # Seed sample incidents if none exist
            inc_service = IncidentService(session)
            _, inc_total = await inc_service.list_incidents(limit=5)
            if inc_total == 0:
                logs_dir = data_dir / "sample_logs"
                for title, severity, log_file, desc in (
                    (
                        "Demo: CUDA OOM on llama-7b-sft",
                        "critical",
                        "pytorch_cuda_oom.log",
                        "Simulated training job crashed during backward pass.",
                    ),
                    (
                        "Demo: Low GPU utilization on resnet50",
                        "medium",
                        "low_util_dataloader.log",
                        "Observed 16-18% GPU utilization with saturated CPU.",
                    ),
                    (
                        "Demo: Missing flash_attn dependency",
                        "high",
                        "missing_dependency.log",
                        "Training container failed during startup imports.",
                    ),
                ):
                    log_path = logs_dir / log_file
                    raw = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
                    await inc_service.create_incident(
                        IncidentCreate(
                            title=title,
                            description=desc,
                            severity=severity,  # type: ignore[arg-type]
                            initial_log=raw or None,
                        ),
                        engineer,
                    )
                print("Created 3 sample incidents.")

            # Ingest sample knowledge docs (deduped by SHA-256)
            docs_dir = data_dir / "sample_docs"
            if docs_dir.exists():
                k_service = KnowledgeService(session, store, embedder, settings)
                ingested = 0
                for md in sorted(docs_dir.glob("*.md")):
                    _, is_dup = await k_service.ingest_bytes(
                        filename=md.name,
                        content=md.read_bytes(),
                        uploaded_by_id=engineer.id,
                        is_sample=True,
                    )
                    if not is_dup:
                        ingested += 1
                print(f"Ingested {ingested} new sample knowledge docs (existing skipped).")
    finally:
        await close_qdrant_client()
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(seed_all())
