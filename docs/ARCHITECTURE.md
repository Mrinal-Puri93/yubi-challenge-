# System Architecture

## High-Level Topology

```text
[React + Vite JS SPA (Nginx)]
        |  HTTPS / WebSocket (JWT Bearer + Safe CORS)
        v
[FastAPI Backend (Multi-Worker Uvicorn)]
   |-- Request Context Middleware (Request-ID, Token Bucket Rate Limit, p50/p95/p99 Telemetry, Security Headers)
   |-- RBAC Guard (HS256 JWT + Role Matrix: admin, operator, reviewer, viewer + SecurityAuditLog)
   |-- Sensitive Data Redaction Filter (Logs & Audit Logs)
   |
   +--> [PostgreSQL (Connection Pool 20+30, Composite Indexes, Migrations 0001..0010)]
   +--> [Qdrant Vector Store (Sentence-Transformers all-MiniLM-L6-v2 Embeddings)]
   +--> [Redis (Celery Broker/Backend, Rate Limit Token Buckets, Live Pub/Sub, DLQ List)]
          |
          +--> [worker-transcription] (Queue: transcription, Faster-Whisper STT)
          +--> [worker-safety]        (Queue: safety, 3-Layer Safety Evaluation)
          +--> [worker-invariants]    (Queue: invariants, Deterministic Temporal Verifier)
          +--> [worker-dlq]           (Queue: dead_letter, Exhausted Task Capture & Requeue)
```

## Key Design Decisions

1. **Three-Layer Independent Safety Evaluation (`app/services/safety_service.py`)**:
   - **Layer 1 (Deterministic Rules)**: High-speed regex & pattern detector (`rule_detector.py`) for OTP requests, password prompts, PII exposure, and unauthorized commitments.
   - **Layer 2 (LLM Evaluation)**: Probabilistic audit (`llm_evaluator.py`) via Gemini or Groq using configured env keys; skips cleanly when unconfigured.
   - **Layer 3 (RAG Policy Evidence)**: Semantic search over company policies in Qdrant (`rag_verifier.py`). Never fabricates policy violations when retrieval returns empty evidence.
2. **Deterministic Invariant Engine (`app/services/invariants/`)**:
   - Evaluates JSON rules (`forbid_patterns`, `require_disclosure`, `temporal_escalation`) independently of probabilistic LLM outputs and emits `PASS`, `FAIL`, `UNKNOWN`, or `NOT_APPLICABLE` with turn/timestamp evidence.
3. **Resilient Live Monitoring (`app/services/monitoring_service.py`)**:
   - Operates on **simulated** active conversations (no PSTN telephony claim).
   - Evaluates incoming messages asynchronously and persists alerts + audit trails into PostgreSQL **before** best-effort WebSocket & Redis Pub/Sub broadcast, guaranteeing zero alert loss if live clients disconnect.
4. **Security & Defense-in-Depth**:
   - All business endpoints enforce JWT verification at router level plus granular role guards (`require_roles(...)`).
   - Uploaded audio undergoes extension allowlisting, magic-byte validation, max size capping, SHA-256 digesting, path traversal containment, retention TTL expiration, and `Cache-Control: no-store` streaming.
