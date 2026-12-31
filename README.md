# GPU Copilot — Agentic GPU Workload Reliability & Optimization Copilot

A production-style, multi-agent AI infrastructure platform for monitoring, diagnosing, sizing, and optimizing ML workloads running on GPU infrastructure.

> **Simulation & Mock Notice:** By default, GPU Copilot runs with `GPU_PROVIDER=simulated`, `LLM_PROVIDER=mock`, and `EMBEDDING_PROVIDER=token_hash` so it runs cleanly on any laptop without GPU hardware or paid API keys. Simulated metrics, sample docs (not official E2E Networks docs), and mock LLM results are explicitly labeled throughout the API and dashboard.

## Problem Statement
AI and DevOps engineers frequently debug CUDA out-of-memory crashes, underutilized GPUs caused by DataLoader starvation, missing container dependencies, oversized/undersized GPU selections, and opaque distributed training failures. GPU Copilot pairs deterministic engineering calculations with LangGraph multi-agent orchestration, citation-aware RAG, and human-approved safe remediation.

## Key Features
- **Multi-Agent LangGraph Orchestration:** Typed `StateGraph` coordinating 6 specialist responsibilities with conditional routing, bounded iterations, persistent execution traces, and human-in-the-loop pause/resume.
- **Deterministic VRAM Estimator:** Computes weights, gradients, optimizer states, activations, CUDA overhead, and safety margin in Python with explicit assumptions — the LLM never fabricates GPU specs or benchmarks.
- **RAG Knowledge Pipeline:** PDF, TXT, Markdown, and JSON ingestion with cleaning, overlapping chunking, SHA-256 deduplication, Qdrant indexing, relevance thresholds (`evidence_sufficient`), citations, and `<untrusted_document_data>` prompt-injection fencing.
- **Allowlisted Safe Execution Sandbox:** No arbitrary LLM shell execution. Every action is validated against Pydantic schemas, risk-tiered (`read_only`, `low_risk_remediation`, `disruptive`), timeout-bounded, approval-gated, and logged to `execution_history`.
- **RBAC & Auth:** Argon2id password hashing, JWT access/refresh tokens with Redis-backed rotation & revocation, `admin` / `engineer` / `viewer` roles, and self-registration locked to least-privilege `viewer`.
- **Dark Infrastructure Dashboard:** Next.js 15 + TypeScript + Tailwind + TanStack Query + Recharts dashboard with 13 views wired strictly to real backend APIs.

## Architecture Diagram

```mermaid
flowchart TB
    UI["Next.js 15 Frontend (TS, Tailwind, TanStack Query, Recharts)"]
    API["FastAPI Backend (/api/v1/*, JWT/RBAC, Rate Limit)"]
    LG["LangGraph StateGraph (6 Specialist Responsibilities)"]
    LLM["LLM Abstraction (mock | openai_compatible)"]
    RAG["RAG Pipeline (Qdrant + token_hash | sentence_transformers)"]
    VRAM["Deterministic VRAM Estimator & Safe Executor"]
    GPU["GPUProvider (Simulated | NVML) + K8s/Slurm/Cloud Interfaces"]
    PG[("PostgreSQL 16 (13 Tables via Alembic)")]
    RD[("Redis 7 (Refresh JTIs, Rate Limits)")]
    QD[("Qdrant (Vectors & Metadata)")]

    UI --> API
    API --> PG
    API --> RD
    API --> LG
    LG --> LLM
    LG --> RAG --> QD
    LG --> VRAM
    VRAM --> GPU
```

## Multi-Agent Workflow

```mermaid
flowchart TD
    START([START]) --> V["Input Validation"]
    V -->|invalid| R["Final Report"]
    V -->|valid| WA["Workload Analyzer (VRAM Math)"]
    WA --> C["Incident Classification"]
    C -->|gpu_recommendation| G["GPU Recommendation"]
    C -->|failure_investigation| F["Failure Investigation"]
    C -->|performance_optimization| P["Performance Optimization"]
    C -->|comprehensive| M["GPU + Failure + Perf"]
    G --> RAG["RAG Knowledge Agent"]
    F --> RAG
    P --> RAG
    M --> RAG
    RAG --> RV["Result Validation"]
    RV --> EP["Execution Plan"]
    EP -->|mutating / disruptive| WAIT["Pause: awaiting_approval"]
    WAIT -->|POST /approve| EX["Execution Agent (Allowlist)"]
    WAIT -->|POST /reject| R
    EP -->|read-only only| EX
    EX --> R --> END([END])
```

## Tech Stack
- **Backend:** Python 3.12 (Docker), FastAPI, Pydantic v2, SQLAlchemy 2.0 (asyncpg), Alembic, Argon2id, PyJWT, httpx, pypdf
- **AI / RAG:** LangGraph, configurable LLM provider (`mock` / `openai_compatible` for OpenAI or Ollama), Qdrant, `token_hash` default embedder (optional `sentence-transformers` extra)
- **Data:** PostgreSQL 16, Redis 7, Qdrant v1.12.5
- **Frontend:** Next.js 15 (App Router, standalone), React 19, TypeScript, Tailwind CSS, TanStack Query, Recharts, lucide-react
- **Testing & Quality:** Pytest, pytest-asyncio, Ruff, Next.js production build & TypeScript strict checks

## Screenshots

### Cluster Overview Dashboard
![Cluster Overview Dashboard](docs/screenshots/dashboard.jpg)

### AI Copilot (Multi-Agent LangGraph Workflow)
![AI Copilot](docs/screenshots/ai-copilot.jpg)

### GPU Sizing & Deterministic Recommendation
![GPU Sizing](docs/screenshots/gpu-sizing.jpg)

### Knowledge Base (Qdrant RAG)
![Knowledge Base](docs/screenshots/knowledge-base.jpg)

## Quick Start (Docker Compose)

```powershell
# 1. Configure environment
Copy-Item .env.example .env
# Optional: if ports 8000/3000 are already in use on your host, set in .env:
# BACKEND_PORT=8010
# FRONTEND_PORT=3010

# 2. Start all services
docker compose up -d --build --wait

# 3. Apply database migrations (all 13 tables)
docker compose exec backend alembic upgrade head

# 4. Seed demo users, simulated GPUs, sample workloads, incidents, and sample docs
docker compose exec backend python -m app.scripts.seed
```

Access URLs (replace ports with `8000`/`3000` if using defaults):
- Frontend Dashboard: `http://localhost:3010`
- Backend OpenAPI Docs: `http://localhost:8010/docs`
- Health / Readiness: `http://localhost:8010/health` and `http://localhost:8010/health/ready`
- Qdrant Dashboard: `http://localhost:6333/dashboard`

Demo credentials seeded by `app.scripts.seed` (override via `SEED_DEMO_PASSWORD`):
- Admin: `admin@gpucopilot.dev` / `DemoPass123!`
- Engineer: `engineer@gpucopilot.dev` / `DemoPass123!`
- Viewer: `viewer@gpucopilot.dev` / `DemoPass123!`

## Testing & Evaluation

```powershell
docker compose exec backend pytest -v
docker compose exec backend ruff check app tests alembic
docker compose exec backend python -m app.evaluation.eval_runner
```

> Evaluation with `LLM_PROVIDER=mock` reports **`mode: "mock_plumbing_only"`** — it verifies deterministic routing, sizing, log parsing, RAG plumbing, and approval gates, **not** real LLM reasoning quality.

## Documentation
- [Architecture](docs/architecture.md)
- [Agent Workflow](docs/agent-workflow.md)
- [Database Design](docs/database-design.md)
- [API Reference](docs/api-reference.md)
- [Security](docs/security.md)
- [Demo Script](docs/demo-script.md)
- [Build Progress](docs/progress.md)

## Future Improvements
- Connect live NVIDIA DCGM/NVML telemetry and E2E Networks TIR cloud pricing/provisioning APIs.
- Implement concrete Kubernetes and Slurm adapters behind existing interfaces.
- Enable `EMBEDDING_PROVIDER=sentence_transformers` and `LLM_PROVIDER=openai_compatible` with hosted or Ollama models for live semantic evaluation.
- Offload long-running ingestion/investigation jobs to Celery workers when cluster scale requires it.
