# API Reference (`/api/v1`)

Interactive OpenAPI docs are available at `http://localhost:<BACKEND_PORT>/docs`.

## Health (Root)
- `GET /health` — Liveness probe (`status`, provider modes, `is_simulated_gpu`)
- `GET /health/ready` — Readiness probe checking PostgreSQL, Redis, and Qdrant (`200` / `503`)

## Authentication
- `POST /api/v1/auth/register` — Registers user with least-privilege `viewer` role (`role` field forbidden)
- `POST /api/v1/auth/login` — Returns access & refresh JWTs
- `POST /api/v1/auth/refresh` — Rotates refresh token (old JTI immediately invalidated in Redis)
- `POST /api/v1/auth/logout` — Revokes refresh token JTI
- `GET /api/v1/auth/me` — Active user profile

## Dashboard & GPUs
- `GET /api/v1/dashboard/overview` — Cluster KPIs, open incidents, pending approvals, `is_simulated`
- `GET /api/v1/dashboard/metrics` — Latest/sampled GPU telemetry points
- `GET /api/v1/gpus` — Paginated GPU inventory
- `GET /api/v1/gpus/{gpu_id}` — GPU detail + latest metric
- `GET /api/v1/gpus/{gpu_id}/metrics` — Historical telemetry snapshots

## Workloads
- `POST /api/v1/workloads` *(Engineer/Admin)* — Create workload
- `GET /api/v1/workloads` — List workloads
- `GET /api/v1/workloads/{workload_id}` — Workload detail
- `PATCH /api/v1/workloads/{workload_id}` *(Engineer/Admin)* — Update workload
- `POST /api/v1/workloads/{workload_id}/analyze` — Deterministic VRAM & GPU fit analysis

## Knowledge Base (RAG)
- `POST /api/v1/knowledge/upload` *(Engineer/Admin)* — Upload PDF/TXT/MD/JSON with dedup & size limit
- `GET /api/v1/knowledge/documents` — List indexed documents
- `GET /api/v1/knowledge/documents/{document_id}` — Document metadata
- `POST /api/v1/knowledge/documents/{document_id}/reindex` *(Engineer/Admin)* — Re-chunk & re-index
- `DELETE /api/v1/knowledge/documents/{document_id}` *(Engineer/Admin)* — Delete from Qdrant & Postgres
- `POST /api/v1/knowledge/search` — Semantic retrieval with scores & `evidence_sufficient` flag

## Incidents, AI Copilot & Approvals
- `POST /api/v1/incidents` *(Engineer/Admin)* — Create incident (with optional initial log)
- `GET /api/v1/incidents` — List incidents
- `GET /api/v1/incidents/{incident_id}` — Incident detail + logs
- `POST /api/v1/incidents/{incident_id}/logs` *(Engineer/Admin)* — Attach log snippet
- `POST /api/v1/incidents/{incident_id}/investigate` *(Engineer/Admin)* — Trigger LangGraph investigation
- `POST /api/v1/ai/chat` — Run full LangGraph workflow
- `POST /api/v1/ai/analyze-workload` — Workload analysis workflow
- `POST /api/v1/ai/recommend-gpu` — Deterministic GPU sizing & recommendation workflow
- `POST /api/v1/ai/optimize-workload` — Performance bottleneck workflow
- `GET /api/v1/executions` — Paginated execution history
- `GET /api/v1/executions/{execution_id}` — Full trace, messages, recommendations, approvals, audit logs
- `GET /api/v1/executions/approvals/pending` — Pending human approval queue
- `POST /api/v1/executions/{execution_id}/approve` *(Engineer/Admin)* — Approve & execute allowlisted actions
- `POST /api/v1/executions/{execution_id}/reject` *(Engineer/Admin)* — Reject pending actions
