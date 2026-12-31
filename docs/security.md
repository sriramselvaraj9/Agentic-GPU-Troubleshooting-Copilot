# Security Controls

- **Authentication:** Argon2id password hashing; signed JWT access and refresh tokens with `typ` enforcement, Redis-backed refresh rotation (reuse returns `401`), and logout revocation.
- **RBAC:** Fresh role lookup from PostgreSQL on every request (`admin`, `engineer`, `viewer`). Self-registration strictly assigns `viewer` and forbids supplying `role` (`extra="forbid"` -> `422`).
- **Rate Limiting:** Redis-backed per-IP fixed-window limiting on `/auth/register`, `/auth/login`, and `/ai/chat`.
- **Upload Security:** File extension allowlist (`pdf`, `txt`, `md`, `json`), size limit (`MAX_UPLOAD_SIZE_MB`), UTF-8/JSON/PDF parsing validation, SHA-256 deduplication.
- **Prompt Injection Defense:** Retrieved RAG documents and uploaded logs are wrapped in `<untrusted_document_data>` / `<untrusted_logs>` tags and screened for override patterns (`injection_suspected` flag). They are never placed in system instructions.
- **Execution Safety:** Zero raw shell execution of LLM outputs. Only registered `ALLOWLISTED_ACTIONS` with Pydantic arg validation (`extra="forbid"`), `asyncio.timeout` guards, human approval gates for mutating/disruptive actions, and immutable `execution_history` audit records.
- **Secrets & Containers:** No hardcoded API keys; `.env` is gitignored; backend and frontend containers run as non-root users (`appuser` / `nextjs`).
