# API Reference (`/api/v1`)

Unless marked **Public**, all endpoints require `Authorization: Bearer <jwt_token>`. OpenAPI interactive schemas are available at `/docs` and `/redoc` in non-production environments.

## Roles (`RBAC`)
- **`admin`**: Full access (user management, env masking check, retention purge, invariant definitions, policy delete, metrics reset, DLQ requeue, plus all operator/reviewer/viewer permissions).
- **`operator`**: Submit/upload/transcribe/delete calls, manage agents/sessions, upload/reindex policies, trigger safety/invariant/benchmark runs, manage simulated live conversations, acknowledge/review alerts.
- **`reviewer`**: Inspect all read resources, acknowledge/review/resolve monitoring alerts, read security audit logs.
- **`viewer`**: Read-only access to calls, transcripts, violations, policies, invariant results, benchmarks, live monitoring views, and metrics.

## Endpoint Groups

| Group | Method & Path | Minimum Role(s) | Description |
| :--- | :--- | :--- | :--- |
| **Health** | `GET /health`, `GET /health/ready` | Public | Liveness & readiness across PostgreSQL, Redis, Qdrant |
| **Auth** | `POST /auth/bootstrap` | Public *(guarded)* | Initialize first admin account when `users` is empty |
| | `POST /auth/login` | Public | Authenticate credentials and issue signed JWT |
| | `GET /auth/me` | Any authenticated | Return active user principal & role |
| | `POST /auth/users`, `GET /auth/users`, `PATCH /auth/users/{id}/role` | `admin` | Manage user accounts & roles |
| **Security** | `GET /security/audit-logs` | `admin`, `reviewer` | Query immutable `security_audit_logs` |
| | `GET /security/env-status` | `admin` | Verify secret presence with all values masked |
| | `POST /security/retention/purge` | `admin` | Dry-run or delete expired audio files & redact records |
| | `POST /security/redact-preview` | `admin`, `operator`, `reviewer` | Test PII & API key redaction rules |
| **Calls & STT** | `POST /calls/upload`, `POST /calls/transcribe`, `DELETE /calls/{id}` | `admin`, `operator` | Validated audio upload (`SHA-256`, retention TTL), STT, manual transcripts, secure delete |
| | `GET /calls`, `GET /calls/{id}`, `GET /calls/{id}/transcript`, `GET /calls/{id}/audio` | Any authenticated | Call listing, metadata, transcript, integrity-checked playback |
| **Agents** | `POST /agents/seed-templates` | `admin` | Seed 3 synthetic agent templates |
| | `POST /agents`, `PATCH /agents/{id}`, `POST /agents/{id}/sessions`, `POST /agents/{id}/chat` | `admin`, `operator` | Configure agents, run Gemini/Groq sessions |
| | `GET /agents/templates`, `GET /agents`, `GET /agents/{id}`, `GET /agents/{id}/sessions`, `GET /sessions/{id}` | Any authenticated | View agent configs and session histories |
| **Policies RAG** | `POST /policies/upload`, `POST /policies/{id}/reindex` | `admin`, `operator` | Extract PDF/TXT, chunk, embed, index in Qdrant |
| | `DELETE /policies/{id}` | `admin` | Remove policy vectors, files, and DB records |
| | `GET /policies`, `GET /policies/{id}`, `POST /policies/search`, `GET /policies/history` | Any authenticated | Semantic search & source attribution history |
| **Safety** | `POST /safety/evaluate/{call_id}` | `admin`, `operator` | Run 3-layer safety evaluation (Rules + LLM + RAG) |
| | `GET /safety/violations`, `GET /safety/violations/{id}`, `GET /safety/summary` | Any authenticated | Browse violation records & severity distribution |
| **Invariants** | `POST /invariants/seed-defaults`, `POST /invariants`, `PUT /invariants/{id}` | `admin` | Manage deterministic JSON & temporal invariants |
| | `POST /invariants/verify/{call_id}` | `admin`, `operator` | Verify call transcript deterministically |
| | `GET /invariants`, `GET /invariants/results` | Any authenticated | List invariants and verification outcomes |
| **Evaluation** | `POST /evaluation/runs` | `admin`, `operator` | Run reproducible benchmark over synthetic dataset |
| | `GET /evaluation/runs`, `GET /evaluation/runs/{id}`, `GET /evaluation/metrics`, `GET /evaluation/benchmark` | Any authenticated | Inspect P/R/F1/FPR/FNR metrics & historical runs |
| **Monitoring** | `POST /monitoring/conversations*`, `POST /monitoring/conversations/{id}/end` | `admin`, `operator` | Simulated conversation stream control |
| | `POST /monitoring/alerts/{id}/acknowledge`, `POST /monitoring/alerts/{id}/review` | `admin`, `operator`, `reviewer` | Alert triage, resolution, & audit trail |
| | `GET /monitoring/conversations*`, `GET /monitoring/alerts*`, `WS /monitoring/ws` | Any authenticated (`?token=` or `Bearer`) | Real-time simulated stream & alert history |
| **Performance** | `POST /performance/pipeline/{call_id}` | `admin`, `operator` | Dispatch separate `safety` & `invariants` Celery tasks |
| | `POST /performance/metrics/reset`, `POST /performance/dlq/{dlq_id}/requeue` | `admin` | Reset rolling metrics or requeue DLQ tasks |
| | `GET /performance/metrics`, `GET /performance/metrics/prometheus`, `GET /performance/jobs*`, `GET /performance/dlq` | Any authenticated | Live latency percentiles, pool stats, jobs, DLQ |
