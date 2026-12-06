# VoiceGuard AI Submission

## Submission Header: Problem 4 – AI Voice Agent Safety & Invariant Verification

- **Candidate Name:** Mrinal Puri
- **Institution & Roll Identifier:** VIT Bhopal University | 23BCE11280
- **GitHub Repository Link:** https://github.com/Mrinal-Puri93/yubi-challenge-
**Target Commit Hash:** `83ebd731b93c259c3a0fb5271d015c0894c0a9fc`

## 1. Problem Definition

AI voice agents are becoming common, but they are not always reliable. They may provide incorrect information, expose sensitive data, or respond in ways that violate safety policies. VoiceGuard AI aims to solve this problem by monitoring voice-agent conversations, identifying unsafe responses, and checking whether agents follow predefined safety rules. Its goal is to make AI voice interactions safer, more reliable, and transparent.

## 2. Solution Approach with Use Case

VoiceGuard AI follows a modular approach that separates audio processing, transcription, policy retrieval, safety evaluation, invariant verification, and reporting.

**User workflow:**

1. The user uploads an audio recording in WAV, MP3, or M4A format.
2. Faster-Whisper converts the audio into text.
3. The system processes the conversation using an AI agent and an LLM provider.
4. RAG retrieves relevant safety policies from the knowledge base.
5. The safety engine identifies privacy risks, unsafe responses, and policy violations.
6. The invariant engine checks predefined safety conditions.
7. Results are stored and displayed through the dashboard.

**Decision trade-offs:** Deterministic rules provide predictable checks, while LLMs help understand conversational context. RAG provides policy-based evidence. SQLite and embedded Qdrant support standalone local operation, while PostgreSQL, external Qdrant, Redis, and Celery support scalable deployments.

## 3. User Interface Design

The frontend is developed using React, Vite, JavaScript, Tailwind CSS, Recharts, and Axios. It provides an interactive dashboard containing:

- **Overview:** Call statistics and safety summaries.
- **Live Monitoring:** Conversation activity and alerts.
- **Call Analytics:** Safety trends and performance data.
- **Agent Management:** Agent configuration and management.
- **Policy Center:** Policy document uploads and management.
- **Safety Evaluation:** Detected violations.
- **Invariant Verification:** PASS, FAIL, UNKNOWN, and NOT_APPLICABLE results.
- **Reports and Settings:** Evaluation reports and configuration.

The interface helps users understand safety issues and review evaluation results.

## 4. System Architecture & Technical Approach

VoiceGuard uses a modular architecture with a React frontend, Python backend, database, AI services, and monitoring components.

**Technology stack:**

- **Backend:** Python, FastAPI, Uvicorn, SQLAlchemy, Alembic, Pydantic, and JWT authentication.
- **Voice Processing:** Faster-Whisper with configurable model, device, and VAD settings.
- **AI and Safety:** LLM provider abstraction, rule-based detection, RAG, and deterministic invariant evaluation.
- **Database:** SQLite WAL for local operation and PostgreSQL for scalable deployments.
- **Vector Database:** Embedded or external Qdrant.
- **Background Processing:** Redis and Celery.
- **Frontend:** React, Vite, Tailwind CSS, Recharts, and Axios.
- **Deployment:** Docker and Docker Compose.

**Domain formulation:**

A conversation is represented as:

\[
C=\{m_1,m_2,\ldots,m_n\}
\]

where each \(m_i\) represents a conversation message.

The safety evaluation is represented as:

\[
S(C)=f(R(C),L(C),P(C))
\]

Here, \(R(C)\) represents rule-based checks, \(L(C)\) represents LLM analysis, and \(P(C)\) represents retrieved policy evidence. This combination supports contextual safety evaluation and independent invariant verification.

## 5. Invariants, Concurrency & Edge Conditions

The system follows important safety conditions:

- Sensitive information must be protected.
- LLM-generated PASS results must not be considered formal proof.
- Every verification result must be traceable.
- Missing evidence must produce UNKNOWN rather than an unsupported PASS.
- Duplicate processing must not create duplicate evaluation records.
- System failures must not silently produce successful verification results.

Testing targets corrupted audio, unsupported formats, long conversations, prompt injection, password or OTP extraction attempts, outdated policies, API timeouts, concurrent requests, and database failures.

## 6. Empirical Benchmarks & Performance Metrics

Performance is evaluated using precision, recall, F1-score, false-positive and false-negative rates, invariant verification results, and API latency percentiles (p50, p95, p99).

The evaluation includes compliant, prohibited, late-disclosure, and unresolved-risk transcripts, along with 256 generated credential-solicitation variants.

The automated test suite can be executed using:

```bash
uv sync --frozen --extra server --extra test --no-install-project
PYTHONPATH=src python -m pytest tests -q
```

The evaluation container can be run using:

```bash
docker compose run --build --rm evaluation
```

Actual benchmark values must be reported from executed test results. A target of 100,000 calls per day is a scalability objective, not a verified result.

## 7. Trade-Off Analysis & Scalability Limits

SQLite provides simple local operation, while PostgreSQL offers better support for larger deployments. Embedded Qdrant reduces setup requirements, whereas external Qdrant supports concurrent service access. LLM analysis improves contextual understanding but adds latency and API costs.

At 10× throughput, potential bottlenecks include transcription, LLM rate limits, vector searches, database connections, and background queues. Proposed improvements include horizontal API scaling, additional workers, database indexing, connection pooling, caching, and vector database optimization.

For container deployment, the project supports:

```bash
docker build -t voiceguard-ai .
docker run --rm -p 8000:8000 voiceguard-ai
```

API documentation is available at `/docs`, and health status at `/api/v1/health`.

## 8. AI Assistance Audit Log (Mandatory)

Development tools include:

- **ChatGPT:** Architecture planning, debugging, and documentation.
- **Google Gemini API:** LLM-based conversation processing, depending on configuration.
- **Antigravity:** AI-assisted development and implementation.
- **GitHub:** Source-code version control.

**AI-generated issue and correction:** During development, Qdrant reported that its local storage directory was already being accessed by another client instance. The issue was caused by concurrent access to embedded storage. The proposed correction was to maintain one shared client instance or use a dedicated Qdrant server. This demonstrates why AI-generated implementations require technical validation.

**Conclusion:** VoiceGuard AI combines speech processing, LLMs, RAG, deterministic verification, and monitoring to improve the safety and reliability of AI voice agents.