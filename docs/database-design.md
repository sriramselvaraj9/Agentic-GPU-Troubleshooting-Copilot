# Database Design

PostgreSQL 16 managed with SQLAlchemy 2.0 async ORM and 3 sequential Alembic migrations:

- **`0001_phase2_core`:**
  - `users` (UUID PK, unique indexed `email`, Argon2id `password_hash`, `role`, `is_active`, timestamps)
  - `projects` (FK `users.id`)
  - `gpu_resources` (unique `external_id`, `gpu_model`, `vram_total_mb`, `provider_type`, `is_simulated`, `metadata_json`)
  - `gpu_metrics` (FK `gpu_resources.id`, composite index `(gpu_id, recorded_at)`, GPU/CPU/RAM/temp/power metrics, `is_simulated`)
  - `workloads` (FK `projects.id`, nullable FK `gpu_resources.id`, full ML training configuration + `config_json`)
- **`0002_knowledge_documents`:**
  - `knowledge_documents` (unique SHA-256 `content_hash`, chunk config, `status`, `is_sample`, `injection_suspected`, FK `users.id`)
- **`0003_agents_and_incidents`:**
  - `incidents` (FK `projects.id`, optional FK `workloads.id`, severity/status/category/root_cause_summary)
  - `incident_logs` (FK `incidents.id`, `log_hash`, `line_count`, `raw_content`)
  - `agent_executions` (unique `thread_id`, `workflow_type`, `status`, `state_json`, `final_report_json`, `iterations`, `total_latency_ms`, `total_tokens`)
  - `agent_messages` (FK `agent_executions.id`, composite index `(execution_id, step_order)`, `tool_name`, `latency_ms`, `token_usage`)
  - `recommendations` (FK `agent_executions.id`, `evidence_json`, `citations_json`, `requires_approval`)
  - `execution_approvals` (FK `agent_executions.id`, `action_name`, `action_params_json`, `risk_level`, `status`, requester/reviewer FKs)
  - `execution_history` (FK `agent_executions.id`, optional FK `execution_approvals.id`, `sandbox_mode`, `status`, `output_summary`, `duration_ms`)

Refresh token JTIs and sliding/fixed-window rate-limit counters are stored in Redis 7 with TTL.
