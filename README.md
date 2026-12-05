# VoiceGuard AI

VoiceGuard AI is an enterprise voice-AI safety platform with policy RAG, deterministic invariant verification, real-time monitoring, benchmark evaluation, and a React operations dashboard.

## Repository layout

- `src/` - modular FastAPI application: API endpoints, services, models, schemas, RAG, safety, workers, and configuration.
- `tests/` - unit, integration, edge-case, and load-test suites.
- `frontend/` - React + Vite dashboard.
- `alembic/` - database migrations.
- `docs/` - architecture and operational documentation.
- `SUBMISSION.md` - challenge problem statement and engineering write-up.

## Architectural execution flow

1. The dashboard uploads audio or submits a transcript to a versioned API.
2. The API authenticates and stores the call or session.
3. Faster-Whisper performs transcription; policy text is indexed through Qdrant.
4. Safety, RAG, and deterministic invariant evaluators run independently.
5. Results are persisted and exposed to monitoring, reporting, and benchmark endpoints.
6. Optional Celery/Redis workers process queued workloads; local mode uses eager execution.

## Run locally

Build and run the sample evaluation and 256 generated adversarial cases in one command:

```bash
docker compose run --build --rm evaluation
```

The evaluation exercises the production invariant engine against compliant, prohibited, late-disclosure, and unresolved-risk transcripts. It exits nonzero on any expected-result mismatch. The container uses the committed `uv.lock`; its evaluation target installs only the locked schema dependency, while the production target builds the full API.

For Windows PowerShell local development:

```powershell
Copy-Item .env.example .env
Copy-Item frontend/.env.example frontend/.env
.\scripts\start_local.ps1
```

Or run services separately:

```powershell
$env:PYTHONPATH = "src"
backend\.venv\Scripts\python.exe -m alembic upgrade head
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

- Dashboard: http://127.0.0.1:5173
- API documentation: http://127.0.0.1:8000/docs

## Automated tests

```powershell
$env:PYTHONPATH = "src"
backend\.venv\Scripts\python.exe -m pytest tests -q
```

Dependencies for a reproducible developer install:

```bash
uv sync --frozen --extra server --extra test --no-install-project
```

## Docker

```bash
docker build --target production -t voiceguard-ai .
docker run --rm -p 8000:8000 voiceguard-ai
```
