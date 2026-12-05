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
