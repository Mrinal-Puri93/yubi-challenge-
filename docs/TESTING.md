# Testing & Verification Guide

## 1. Backend Tests (`pytest` + `Hypothesis`)

From `backend/` (using the configured virtual environment):
```bash
python -m pytest -v
```

Test suites cover:
- `tests/test_health.py` & `tests/test_exceptions.py`: Health probes, readiness `503` handling, structured JSON error envelopes.
- `tests/test_calls.py`: Audio WAV/MP3/M4A upload validation, magic-byte rejection, size limits, Faster-Whisper mocked transcription, manual transcript parsing.
- `tests/test_agents.py`: Agent CRUD, template seeding, Gemini/Groq provider abstraction, token/latency persistence, error/rate-limit handling.
- `tests/test_policies.py`: Policy PDF/TXT extraction, chunking, vector storage, semantic search, reindexing, deletion, evidence hooks.
- `tests/test_safety.py`: 3-layer evaluation (rules, LLM, RAG), missing-policy non-assumption rule.
- `tests/test_invariants.py`: Deterministic verification & Hypothesis property-based invariant checks.
- `tests/test_evaluation.py`: Precision/Recall/F1/FPR/FNR math, synthetic labelled dataset coverage, reproducible benchmark runs.
- `tests/test_monitoring.py`: WebSocket ping/pong, DB alert persistence under WS/Redis failure, alert acknowledge/review & audit trail.
- `tests/test_performance.py`: Celery queue routing, exponential backoff calculation, composite DB indexes, retry recovery, DLQ capture/requeue, HTTP 429 rate-limiter.
- `tests/test_security.py`: JWT authentication `401` enforcement (REST & WS `1008`), PBKDF2 login, RBAC `403` enforcement, PII/API key redaction & log filter, audio SHA-256 verification, retention purge & deletion, restricted CORS & security headers.

## 2. Frontend Checks (JavaScript-Only Verification)

From `frontend/`:
```bash
npm run lint
npm run test
npm run build
```

Verify no TypeScript files exist in `frontend/` or repository source:
- Ensure zero `.ts`, `.tsx`, or `tsconfig.json` files outside `node_modules` / `.venv` / `dist`.

## 3. Load & Scalability Benchmarks

See [PHASE9_PERFORMANCE_REPORT.md](PHASE9_PERFORMANCE_REPORT.md) for measured baseline vs optimized throughput, latency percentiles (`p50`, `p95`, `p99`), bottlenecks fixed, and instructions for running [locustfile.py](../backend/load_tests/locustfile.py) or [run_benchmark.py](../backend/load_tests/run_benchmark.py).
