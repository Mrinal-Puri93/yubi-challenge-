# VoiceGuard AI

Enterprise Voice AI Safety, RAG Policy Intelligence, Deterministic Invariant Verification, Real-Time Simulated Monitoring, and Scalability Platform (Standalone Local Mode — Zero Docker Required).

## Stack
- **Frontend (`frontend/`)**: React + Vite + Tailwind CSS v4 + Recharts + React Router + Axios (**100% JavaScript / `.jsx` & `.js` — zero TypeScript**).
- **Backend (`backend/`)**: Python + FastAPI + Uvicorn + SQLAlchemy 2.0 + Alembic migrations (`0001`–`0010`) + local SQLite (WAL mode) or PostgreSQL + embedded Qdrant (`local://`) or Qdrant HTTP + eager or Celery/Redis worker queues.

---

## Running Locally (No Docker)

1. Configure `.env` and `frontend/.env` (local SQLite DB + embedded Qdrant are preconfigured in `.env`):
   ```bash
   cp .env.example .env
   cp frontend/.env.example frontend/.env
   ```
2. Apply Alembic database migrations and start the backend API (`backend/`):
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m alembic upgrade head
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. Start the React Vite frontend (`frontend/`):
   ```powershell
   cd frontend
   npm install
   npm run dev -- --host 127.0.0.1 --port 5173
   ```
   Or launch both using [scripts/start_local.ps1](scripts/start_local.ps1).
4. Open `http://localhost:5173` (API docs at `http://localhost:8000/docs`).

---

## Documentation
- [Installation Guide](docs/INSTALLATION.md)
- [Environment Variable Guide](docs/ENVIRONMENT.md)
- [Architecture Documentation](docs/ARCHITECTURE.md)
- [API Reference](docs/API_REFERENCE.md)
- [Database Schema Documentation](docs/DATABASE_SCHEMA.md)
- [Testing & Verification Guide](docs/TESTING.md)
- [Phase 9 Load Test & Performance Report](docs/PHASE9_PERFORMANCE_REPORT.md)
