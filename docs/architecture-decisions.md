# Phase 1 Scope & Approved Design Decisions

## Active Phase 1 Scope
- Project root structure, `.gitignore`, `.env.example`, `docker-compose.yml`
- Backend FastAPI scaffolding (Python 3.12 inside Docker)
- Connectivity modules for PostgreSQL 16, Redis 7, and Qdrant
- `GET /health` (liveness) and `GET /health/ready` (readiness) endpoints
- Initial pytest unit and integration tests

## Deferred to Subsequent Phases
- **Phase 2:** SQLAlchemy models, Alembic migrations, JWT auth/RBAC, workload APIs, simulated GPU provider with deterministic VRAM/resource math
- **Phase 3:** LLM provider abstraction (`mock` default), typed multi-agent LangGraph `StateGraph` with observability traces & evaluation dataset
- **Phase 4:** RAG ingestion pipeline, Qdrant indexing, Knowledge Agent, retrieval relevance evaluation
- **Phase 5:** GPU monitoring, incident investigation, optimization, approval-gated execution sandbox
- **Phase 6:** Next.js + TypeScript + Tailwind + Recharts + TanStack Query frontend
- **Phase 7:** Full integration tests, evaluation benchmark reporting, security validation, docs

## Approved Cross-Cutting Requirements
1. Keep layers separate: API routes, services, repositories, infrastructure adapters.
2. Avoid duplicate functionality and unnecessary dependencies.
3. Every agent must have typed I/O schemas, dedicated tools, error handling, retry limits, unit tests, and execution traces.
4. Deterministic GPU resource calculations (model params, precision, overhead, available VRAM, safety margin) — LLM explains results only.
5. AI evaluation module measuring root-cause accuracy, GPU recommendation correctness, RAG relevance, evidence attribution, structured output validity, and workflow success rate using actual test runs only.
6. Observability tracking execution time, agent transitions, tool calls, errors, LLM token usage when supported, workflow status, and execution history.
