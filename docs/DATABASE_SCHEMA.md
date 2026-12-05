# Database Schema Documentation

VoiceGuard AI uses **PostgreSQL 16** managed via **SQLAlchemy 2.0** and **Alembic** migrations (`0001_initial_foundation` -> `0010_security_auth_audit_retention`).

## Alembic Revision Chain
- `0001_initial_foundation`: Baseline setup.
- `0002_calls_and_transcripts`: `calls`, `transcripts`.
- `0003_agents_and_sessions`: `agents`, `agent_sessions`, `session_messages`.
- `0004_policies_and_rag`: `policy_documents`, `policy_chunks`, `policy_retrievals`.
- `0005_safety_evaluations`: `safety_evaluations`, `safety_violations`.
- `0006_invariants_and_results`: `invariants`, `invariant_verification_results`.
- `0007_evaluation_benchmark`: `evaluation_runs`, `evaluation_sample_results`.
- `0008_live_monitoring_alerts`: `live_conversations`, `live_messages`, `monitoring_alerts`, `alert_audit_logs`.
- `0009_scalability_indexes_and_queues`: `task_jobs`, `dead_letter_tasks`, plus composite indexes (`ix_calls_status_created_at`, `ix_calls_agent_name_created_at`, `ix_safety_eval_call_evaluated_at`, `ix_safety_eval_risk_evaluated_at`, `ix_safety_viol_sev_cat_eval`, `ix_safety_viol_call_eval`, `ix_inv_res_call_inv_verified`, `ix_inv_res_status_verified`, `ix_mon_alerts_status_sev_triggered`).
- `0010_security_auth_audit_retention`: `users`, `security_audit_logs`, plus `calls.file_sha256`, `calls.retention_expires_at`, `calls.purged_at`.

## Primary Relational Tables

| Table | Purpose | Key Indexes / Constraints |
| :--- | :--- | :--- |
| `users` | Authenticated operators/admins/reviewers/viewers (`pbkdf2_sha256`) | Unique `username`, `email`; indexed `role`, `is_active` |
| `security_audit_logs` | Immutable record of auth events, RBAC denials, mutations, retention purges | `(actor_username, created_at)`, `(action, outcome, created_at)` |
| `calls` | Audio uploads & manual call metadata, SHA-256 checksum, retention expiry | `(status, created_at)`, `(agent_name, created_at)`, `retention_expires_at` |
| `transcripts` | Full transcript text & JSON timestamped segments | Unique FK `call_id -> calls.id` (`CASCADE`) |
| `agents` / `agent_sessions` / `session_messages` | LLM simulation personas, session state, token & latency history | FK `agent_id`, `session_id` |
| `policy_documents` / `policy_chunks` / `policy_retrievals` | Uploaded policy files, chunked text, Qdrant point IDs, retrieval history | Unique `(policy_key, version)`, `qdrant_point_id` |
| `safety_evaluations` / `safety_violations` | 3-layer evaluation summaries & individual violation evidence records | `(call_id, evaluated_at)`, `(severity, violation_category, evaluated_at)` |
| `invariants` / `invariant_verification_results` | Custom/default JSON rules & verification evidence records | Unique `code`; `(call_id, invariant_id, verified_at)` |
| `evaluation_runs` / `evaluation_sample_results` | Synthetic benchmark runs with seeds & P/R/F1/FPR/FNR metrics | FK `run_id -> evaluation_runs.id` |
| `live_conversations` / `live_messages` / `monitoring_alerts` / `alert_audit_logs` | Simulated live streams, persisted alerts, immutable alert triage trail | `(status, severity, triggered_at)` |
| `task_jobs` / `dead_letter_tasks` | Distributed Celery queue execution state & exhausted DLQ tasks | `(queue_name, status, created_at)`, `(status, failed_at)` |

## Qdrant Vector Schema
- Collection: `${QDRANT_POLICY_COLLECTION}` (default: `voiceguard_policies`)
- Embedding dimensions: `384` (from `sentence-transformers/all-MiniLM-L6-v2`), Cosine similarity distance.
- Payload fields: `policy_id`, `policy_key`, `policy_title`, `category`, `version`, `chunk_id`, `chunk_index`, `page_number`, `content`.
