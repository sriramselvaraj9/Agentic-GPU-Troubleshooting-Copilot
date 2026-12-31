# Architecture Overview

GPU Copilot uses a layered modular architecture keeping HTTP transport, domain services, persistence repositories, infrastructure adapters, RAG, and LangGraph orchestration strictly separated:

- **API Layer (`backend/app/api/`):** Thin FastAPI routes handling validation, RBAC guards, and response serialization.
- **Service Layer (`backend/app/services/`):** Domain orchestration (`AuthService`, `GPUService`, `WorkloadService`, `DashboardService`, `KnowledgeService`, `IncidentService`, `AIService`).
- **Repository Layer (`backend/app/repositories/`):** Async SQLAlchemy 2.0 queries isolated from business logic.
- **Infrastructure Layer (`backend/app/infrastructure/`):**
  - `GPUProvider` ABC with `SimulatedGPUProvider` (default) and optional `NVMLGPUProvider`.
  - Deterministic `vram_estimator.py`.
  - Allowlisted `safe_executor.py`.
  - Interface-only contracts for Kubernetes (`k8s_interface.py`), Slurm (`slurm_interface.py`), and Cloud GPU providers (`cloud_interface.py`, e.g., future E2E Networks TIR).
- **LLM & RAG (`backend/app/llm/`, `backend/app/rag/`):** Provider-agnostic LLM completions (`mock` / `openai_compatible`), extraction/chunking/dedup pipeline, Qdrant storage, and citation-aware retrieval.
- **Agent Orchestration (`backend/app/agents/`):** Real `langgraph` `StateGraph` coordinating specialist nodes over shared `AgentState`.
- **Frontend (`frontend/`):** Next.js 15 standalone app communicating exclusively over REST with JWT access/refresh rotation.
