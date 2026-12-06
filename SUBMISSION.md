# VoiceGuard AI Submission

## Problem Definition

Voice interactions require high-confidence safety controls across transcription, policy grounding, deterministic verification, monitoring, and reporting. The system must evaluate content reliably, preserve operational evidence, and remain runnable in a local standalone environment.

## Approach

VoiceGuard separates ingestion, transcription, safety evaluation, policy retrieval, invariant verification, persistence, and presentation into modular components. SQLite and embedded Qdrant provide zero-Docker local operation, while PostgreSQL, external Qdrant, Redis, and Celery remain supported for scalable deployments.

## Technical Engineering

- **Backend:** Python, FastAPI, Uvicorn, SQLAlchemy, Alembic, Pydantic, and JWT authentication.
- **Voice processing:** Faster-Whisper transcription with configurable model, device, and VAD settings.
- **Safety:** Provider abstraction, rule detection, policy RAG, and deterministic invariant evaluation.
- **Data:** SQLite WAL for local operation, with PostgreSQL support and migration versioning.
- **Frontend:** React, Vite, Tailwind CSS, Recharts, and Axios.
- **Architecture:** Modular `src/app` package with API, service, domain, worker, and infrastructure layers.
- **Verification:** Unit, integration, edge-case, invariant, benchmark, and load-test coverage in `tests/`.

## Execution Flow

```text
Client -> API authentication -> call/session storage -> transcription
       -> safety rules -> RAG policy verification -> invariant evaluation
       -> persisted results -> monitoring/reporting dashboard
```

## Evaluation and Benchmarking

Run the end-to-end sample and adversarial evaluation in one command:

```bash
docker compose run --build --rm evaluation
```

This checks bundled compliant, prohibited, late-disclosure, and unresolved-risk transcripts, then generates 256 credential-solicitation variants. The container uses a digest-pinned Python base image, hash-pinned uv bootstrap, and `uv.lock`.

Run the automated suite:

```bash
uv sync --frozen --extra server --extra test --no-install-project
PYTHONPATH=src python -m pytest tests -q
```

Use `docker build -t voiceguard-ai .` and `docker run --rm -p 8000:8000 voiceguard-ai` for a containerized smoke deployment. The API contract is available at `/docs` and health status at `/api/v1/health`.

## Security and Reliability

Sensitive values are supplied through environment variables and excluded from Git. Authentication, audit endpoints, redaction, rate limiting, migration checks, and startup validation are included. Local storage and vector indexes are persisted outside source control.

# Submission Header: Problem 4 – AI Voice Agent Safety & Invariant Verification
**Candidate Name:** Mrinal Puri
**Institution & Roll Identifier:** VIT Bhopal University | 23BCE11280
**GitHub Repository Link:** [https://github.com/Mrinal-Puri93/yubi-challenge-](https://github.com/Mrinal-Puri93/yubi-challenge-)
**Target Commit Hash:** `83ebd731b93c259c3a0fb5271d015c0894c0a9fc`

## 1. Problem Definition
VoiceGuard AI addresses the safety and reliability challenges of autonomous AI voice agents. These agents communicate with users through natural language and may generate incorrect information, disclose sensitive data, violate policies, or make unauthorized commitments.

The objective is to build a platform that monitors voice-agent conversations, detects safety violations, verifies predefined system invariants, and generates evaluation reports using Large Language Models (LLMs), Retrieval-Augmented Generation (RAG), and deterministic rule-based verification.

## 2. Solution Approach with Use Case
**Overall solution from the user's point of view:**

1. The user uploads an audio recording in WAV, MP3, or M4A format.
2. The system converts audio into text using Faster-Whisper.
3. The user configures or simulates an AI voice agent.
4. The agent processes conversations using an LLM.
5. RAG retrieves relevant safety policies from the knowledge base.
6. The safety engine checks for privacy violations, unsafe responses, and policy violations.
7. The invariant engine verifies predefined safety conditions.
8. The dashboard displays violations, verification results, and evaluation metrics.
**Decision trade-offs and rationale:**

A hybrid safety engine combines deterministic rules with LLM-based contextual analysis. RAG provides relevant policy evidence instead of relying entirely on model knowledge. FastAPI supports backend API development, while PostgreSQL and Qdrant separately manage structured data and vector embeddings. Simulated conversations are prioritized initially to reduce the complexity of direct telephone integration.

## 3. User Interface Design
The frontend uses React, Vite, JavaScript, and Tailwind CSS. It provides an interactive dashboard with the following sections:

- **Overview:** Displays total calls, violations, and agent activity.
- **Live Monitoring:** Shows conversations and detected alerts.
- **Call Analytics:** Presents conversation statistics and safety trends.
- **Agent Management:** Manages AI agents.
- **Policy Center:** Uploads and manages safety documents.
- **Safety Evaluation:** Displays detected violations.
- **Invariant Verification:** Shows PASS, FAIL, UNKNOWN, and NOT_APPLICABLE results.
- **Reports and Settings:** Provides evaluation summaries and configuration options.
Charts, status indicators, and interactive tables help users understand system performance.

## 4. System Architecture & Technical Approach
VoiceGuard AI follows a modular architecture consisting of a React frontend, FastAPI backend, database layer, AI services, and monitoring components.

**Technology selection:**

- React, Vite, and JavaScript for the frontend.
- Python and FastAPI for backend APIs.
- PostgreSQL for structured records.
- Qdrant for vector storage and semantic retrieval.
- Sentence Transformers for generating embeddings.
- Gemini/Groq APIs for LLM-based processing, depending on configuration.
- Faster-Whisper for speech-to-text conversion.
- Redis and Celery for background processing.
- Docker for service packaging and deployment.
**Domain formulation:**

A conversation is represented as:

[
C={m_1,m_2,\ldots,m_n}
]

where each (m_i) represents a message. The system evaluates messages against safety rules and retrieves relevant policies.

[
S(C)=f(R(C),L(C),P(C))
]

Here, (R(C)) represents rule-based checks, (L(C)) represents LLM analysis, and (P(C)) represents retrieved policy evidence. The invariant engine independently verifies mandatory conditions.

## 5. Invariants, Concurrency & Edge Conditions
The system follows these essential invariants:

- Sensitive information must be identified and protected.
- LLM-generated PASS results must not be treated as formal proof.
- Every verification result must be traceable to its conversation and rule.
- Missing evidence must produce UNKNOWN instead of an unsupported PASS.
- Duplicate processing should not create duplicate evaluation records.
- System failures must not silently produce successful verification results.
Testing should cover corrupted audio, unsupported formats, long conversations, prompt injection, attempts to extract passwords or OTPs, outdated policies, LLM timeouts, simultaneous evaluation requests, and database connection failures.

## 6. Empirical Benchmarks & Performance Metrics
Performance will be evaluated using precision, recall, F1-score, false-positive and false-negative rates, invariant verification rates, and API latency percentiles (p50, p95, p99).

A labelled dataset containing safe, unsafe, ambiguous, and adversarial conversations will be used for evaluation.

The intended environment includes Python, FastAPI, PostgreSQL, Qdrant, Redis, and React. Actual performance depends on hardware, network conditions, and the configured AI providers. A target of 100,000 calls per day is a scalability objective, not a verified result. Benchmark values must be reported only after successful testing.

## 7. Trade-Off Analysis & Scalability Limits
Deterministic rules provide predictable results, while LLMs understand complex conversational context but introduce latency and API costs. PostgreSQL handles structured records, whereas Qdrant supports semantic search. Background workers prevent lengthy transcription and evaluation tasks from blocking API requests.

At 10× throughput, potential bottlenecks include LLM rate limits, transcription processing, database connections, vector searches, and task queues.

Proposed improvements include horizontal API scaling, additional Celery workers, database indexing, connection pooling, caching frequently retrieved policies, and Qdrant optimization.

## 8. AI Assistance Audit Log (Mandatory)
Development assistance includes:

- **ChatGPT:** Architecture planning, debugging, documentation, and implementation guidance.
- **Google Gemini API:** Intended LLM provider for conversation processing, depending on project configuration.
- **GitHub:** Source-code version control.

**Conclusion:** VoiceGuard AI combines LLM analysis, RAG, deterministic verification, and monitoring to improve the safety, reliability, and transparency of AI voice agents