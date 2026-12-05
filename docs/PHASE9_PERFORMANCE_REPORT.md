# VoiceGuard AI — Phase 9 Scalability & Performance Engineering Report

**Date:** 2026-12-04  
**Target Design Workload:** 100,000 calls/day (`1.16 calls/sec` steady-state average; `3.5–11.6 calls/sec` at 3x–10x peak burst).

---

## 1. Architecture & Implemented Scalability Controls

1. **Separated Celery Worker Queues (`backend/app/workers/`)**:
   - `transcription` (`app.workers.transcription_tasks.transcribe_call_task`) — isolated Faster-Whisper CPU/GPU audio worker queue (`TRANSCRIPTION_WORKER_CONCURRENCY=4`).
   - `safety` (`app.workers.safety_tasks.evaluate_safety_task`) — isolated 3-layer safety evaluation queue (`SAFETY_WORKER_CONCURRENCY=8`).
   - `invariants` (`app.workers.invariant_tasks.verify_invariants_task`) — isolated deterministic JSON & multi-turn invariant verification queue (`INVARIANT_WORKER_CONCURRENCY=16`).
   - `dead_letter` (`app.workers.dlq_tasks.resilient_recovery_task`) — dedicated Dead-Letter Queue (`DLQ_WORKER_CONCURRENCY=2`) with persistent PostgreSQL (`dead_letter_tasks`) and Redis (`voiceguard:dlq`) capture.
2. **Exponential Backoff Retries & Dead-Letter Recovery**:
   - Implemented `compute_backoff_seconds()` (`min(max_seconds, base_seconds * 2^attempt)`), `task_acks_late=True`, `task_reject_on_worker_lost=True`, and `worker_prefetch_multiplier=1`.
   - Exhausted failures automatically transition `TaskJob` -> `dead_lettered`, persist `DeadLetterTask` (`pending_review`), push onto Redis `voiceguard:dlq`, and support one-click/API recovery via `POST /api/v1/performance/dlq/{dlq_id}/requeue`.
3. **Database Connection Pooling & Composite Indexes**:
   - Configurable pooling in `app/db/session.py` (`db_pool_size=20`, `db_max_overflow=30`, `db_pool_timeout=30`, `db_pool_recycle=1800`, `db_pool_pre_ping=True`), plus SQLite WAL mode + `busy_timeout=5000`/`20000ms` for local test concurrency.
   - Added Alembic revision `0009_scalability_indexes_and_queues` creating composite indexes across `calls`, `safety_evaluations`, `safety_violations`, `invariant_verification_results`, `monitoring_alerts`, `task_jobs`, and `dead_letter_tasks`.
4. **Hybrid API Rate Limiting & Real-Time Telemetry**:
   - Token-bucket rate limiter (`app/core/rate_limiter.py`) with Redis Lua backend + thread-safe local memory fallback returning `X-RateLimit-*` headers and `429 Too Many Requests` (`Retry-After`).
   - Rolling window telemetry (`app/core/metrics.py`, `GET /api/v1/performance/metrics`, `GET /api/v1/performance/metrics/prometheus`) tracking exact HTTP p50/p95/p99 latencies, DB query latencies, SQLAlchemy pool saturation, and queue wait/processing times.
5. **Dockerized Multi-Container Topology**:
   - Updated `docker-compose.yml` with multi-worker `backend` (`uvicorn --workers 4`), dedicated `worker-transcription`, `worker-safety`, `worker-invariants`, `worker-dlq`, shared audio volume, and an optional `locust` service (`--profile loadtest`).

---

## 2. Bottlenecks Identified & Fixed During Load Testing

### Bottleneck #1 — Synchronous Redis Probe Stalling the FastAPI Event Loop (~516 ms -> 3.2 ms)
- **Observation**: Initial baseline probes (`POST /api/v1/calls/transcribe` under `RATE_LIMIT_ENABLED=true` when Redis was unreachable) exhibited **516.7 ms** single-request latency and caused **1/15 concurrent requests (6.7%) to hit an 8,000 ms `ReadTimeout`** in a 15-thread burst. Unguarded concurrent calls into `RateLimiter._get_redis()` stalled on TCP connect inside the async request middleware.
- **Fix**: Added single-flight non-blocking locking (`_redis_probe_lock.acquire(blocking=False)`), fail-fast `0.05s` Redis timeouts, and a `60s` circuit breaker to `RateLimiter`.
- **Verified Impact**: Subsequent requests dropped from `516.7 ms` to **2.67–3.29 ms** middleware overhead (`>100x` reduction on local fallback).

### Bottleneck #2 — Connection Pool Deadlock Under Eager Queue Dispatch (`16.1%` Errors -> `0.0%` Errors)
- **Observation**: Running `stage1_sustained_mixed_15u` triggered **15/93 request timeouts (`16.13%` error rate, p95 `15,012 ms`)** followed by total pool hang on `/api/v1/performance/metrics`. Root cause:
  1. SQLite `QueuePool` ignored `db_pool_size=20, max_overflow=30` and defaulted to `5 + 10 = 15` connections.
  2. `_dispatch_task_to_queue` kept the outer HTTP `Depends(get_db)` connection checked out while spawning eager worker tasks that called `get_worker_session()` — attempting to check out nested connections (`1 + 1 = 2` connections/thread), deadlocking all 15 connections simultaneously.
- **Fix**: Applied `pool_size=settings.db_pool_size, max_overflow=settings.db_max_overflow` uniformly in `app/db/session.py`, and explicitly released (`db.commit(); db.close()`) the outer request session prior to eager task execution in `app/services/performance_service.py`.
- **Verified Impact**: Re-running the full 4-stage load benchmark reduced errors from **16.13% to 0.00%** across all 1,308 server requests (`pool checkedout: 0, overflow: 0`).

### Bottleneck #3 — Loop `db.flush()` Lock Amplification in Invariant Verification
- **Observation**: `verify_call_invariants` executed 6 individual `db.flush()` round-trips inside a loop for every call verification, holding SQLite write locks unnecessarily long under burst concurrency.
- **Fix**: Replaced loop flushes with batched `db.add_all(saved_results)` + single `db.flush(); db.commit()`.

---

## 3. Empirical Load Test Results (`backend/load_tests/latest_benchmark_results.json`)

> **Test Environment Note**: Executed on a local Windows host against single-process `uvicorn app.main:app` with SQLite (WAL mode, pooled `20+30`), `CELERY_TASK_ALWAYS_EAGER=true`, `auto_transcribe=false` on audio uploads, and `run_llm=false, run_rag=false` on safety evaluation. Native `locust` CLI import is blocked on this Windows host by Application Control (`geventhttpclient._parser.pyd`), so the identical `load_tests/locustfile.py` scenarios were driven via our concurrent `ThreadPoolExecutor` harness (`load_tests/run_benchmark.py`). Docker/Linux hosts can run `docker compose --profile loadtest up` directly.

| Benchmark Stage | Concurrency | Server Requests | Server RPS | Error Rate | Server p50 (ms) | Server p95 (ms) | Server p99 (ms) | DB Queries | DB p95 (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Stage 1: Sustained Mixed Workload** (`transcribe`, `upload`, `safety`, `pipeline`, `read`) | 15 threads (6.35s) | 307 | **48.35** | **0.0%** | 124.56 | 724.25 | 1447.01 | 2,103 | 44.27 |
| **Stage 2: Aggressive Burst Spike** (zero-wait mixed burst) | 40 threads (7.86s) | 308 | **39.18** | **0.0%** | 527.23 | 2568.44 | 3519.22 | 2,273 | 85.29 |
| **Stage 3: Audio WAV Upload Throughput** (`auto_transcribe=false`) | 20 threads (5.21s) | 330 | **63.36** | **0.0%** | 243.81 | 289.46 | 489.28 | 1,047 | 0.93 |
| **Stage 4: Safety Rule Evaluation Throughput** (`run_llm=false, run_rag=false`) | 20 threads (5.18s) | 363 | **70.09** | **0.0%** | 232.42 | 404.06 | 1048.52 | 1,488 | 53.69 |

### Queue & Recovery Observed Timings
- **Safety Worker Queue (Stage 1, 41 jobs)**: `completed=41, dead_lettered=0`, processing `avg=38.66 ms` (`p50=21.01 ms`, `p95=77.56 ms`).
- **Invariant Worker Queue (Stage 1, 41 jobs)**: `completed=41, dead_lettered=0`, processing `avg=60.50 ms` (`p50=34.96 ms`, `p95=188.39 ms`).
- **Transient Worker Failure & DLQ Requeue Recovery (`tests/test_performance.py`)**:
  - Verified transient failure (`fail_times=2 <= max_retries=3`) automatically recovered on attempt 3 with `status="completed"`.
  - Verified persistent failure (`fail_times=5 > max_retries=3`) persisted `DeadLetterTask` (`pending_review`) and recovered cleanly via `POST /api/v1/performance/dlq/{dlq_id}/requeue` to `status="resolved"`.

---

## 4. Honest Capacity Assessment vs. 100,000 Calls/Day Target

- **What IS demonstrated by measured results**:
  - The API ingestion, audio storage, Layer-1 deterministic rule checks, deterministic invariant engine, connection-pooled database writes, and rate-limiter layers sustained **39.18–70.09 RPS** (`3.38M–6.05M requests/day` equivalent HTTP throughput) with **0.0% HTTP errors** — comfortably above the **1.16 calls/sec average** (`3.5–11.6 calls/sec` peak burst) required at the HTTP/metadata/deterministic tier.
- **What is NOT yet demonstrated end-to-end and must NOT be claimed yet**:
  - Full **100,000 calls/day end-to-end production capacity** with real multi-minute **Faster-Whisper CPU/GPU audio transcription**, **live Layer-2 LLM calls** (Gemini/Groq network latency and external rate limits), **live Qdrant RAG queries**, **PostgreSQL multi-writer concurrency**, and **multi-container Redis/Celery workers** was not load-tested because Docker Desktop, PostgreSQL, Redis, and Qdrant daemons were offline on the local Windows test host.
  - Achieving 100,000 full audio+LLM calls/day in production will require running the multi-container `docker-compose.yml` stack against PostgreSQL + Redis + Qdrant and scaling `worker-transcription` horizontally according to actual audio duration and GPU/CPU hardware.
