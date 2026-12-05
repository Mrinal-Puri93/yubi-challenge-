# Installation Guide

## Prerequisites
- **Python**: `3.11+` (`3.14` supported with `.venv` environment)
- **Node.js**: `20+` or `22+` with `npm`
- **Docker & Docker Compose** (v2 plugin): required for containerized PostgreSQL, Redis, Qdrant, Celery workers, and Nginx deployment.

---

## 1. Clone & Configure Environment Files

```bash
cp .env.example .env
cp frontend/.env.example frontend/.env
```

Review `.env` and update `JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, and optional LLM keys (`GEMINI_API_KEY`, `GROQ_API_KEY`) before starting. See [ENVIRONMENT.md](ENVIRONMENT.md).

---

## 2. Backend Installation (`backend/`)

```bash
cd backend
python -m venv .venv
```

Activate virtual environment:
- **Linux/macOS**: `source .venv/bin/activate`
- **Windows PowerShell**: `.\.venv\Scripts\Activate.ps1`

Install runtime & development dependencies:
```bash
pip install -r requirements.txt
```

Apply Alembic migrations against PostgreSQL:
```bash
alembic upgrade head
```

Start the FastAPI backend:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Verify health:
```bash
curl http://localhost:8000/api/v1/health
```

---

## 3. Frontend Installation (`frontend/`)

> Note: Frontend uses **React + Vite + JavaScript only** (no TypeScript).

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Click **Sign In** in the top bar -> **Initialize Dev Admin** (when `AUTH_BOOTSTRAP_ENABLED=true`) and sign in with your configured `AUTH_BOOTSTRAP_ADMIN_USERNAME` and `AUTH_BOOTSTRAP_ADMIN_PASSWORD`.
