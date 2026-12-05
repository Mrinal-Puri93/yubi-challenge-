# Environment Variable Guide

Root configuration lives in `.env` (templated from [`.env.example`](../.env.example)), and Vite build-time variables live in `frontend/.env` (`frontend/.env.example`).

> **Security Rule**: Never commit real `.env` secrets or API keys. Secrets must only be supplied via environment variables or secret managers. In `APP_ENV=production`, startup fails closed if `JWT_SECRET_KEY` is still the development default (`< 32 chars`) or if `CORS_ORIGINS` contains `*`.

## Backend Environment Variables

| Category | Variable | Default | Description |
| :--- | :--- | :--- | :--- |
| **App** | `APP_NAME` | `VoiceGuard AI` | Service display name |
| | `APP_ENV` | `development` | `development`, `staging`, or `production` |
| | `DEBUG` | `true` | Enables verbose request logging; set `false` in production |
| | `LOG_LEVEL` | `INFO` | Logging verbosity (`INFO`, `WARNING`, `ERROR`) |
| **Server & CORS** | `BACKEND_HOST` / `BACKEND_PORT` | `0.0.0.0` / `8000` | FastAPI listen address |
| | `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated trusted origins (never `*` with credentials in production) |
| | `CORS_ALLOW_METHODS` | `GET,POST,PUT,PATCH,DELETE,OPTIONS` | Explicit allowed HTTP methods |
| | `CORS_ALLOW_HEADERS` | `Authorization,Content-Type,X-Request-ID,X-RateLimit-Client` | Explicit allowed request headers |
| **PostgreSQL & Pooling** | `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | `localhost`, `5432`, `voiceguard`, `voiceguard_dev_password`, `voiceguard_db` | Primary relational DB connection |
| | `DATABASE_URL_OVERRIDE` | *(unset)* | Optional full SQLAlchemy URL override |
| | `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | `20` / `30` | SQLAlchemy connection pool sizing |
| | `DB_POOL_TIMEOUT` / `DB_POOL_RECYCLE` | `30` / `1800` | Pool checkout timeout and recycle seconds |
| **Redis & Qdrant** | `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB`, `REDIS_PASSWORD` | `localhost`, `6379`, `0`, `""` | Pub/Sub, rate limit, Celery broker |
| | `QDRANT_HOST`, `QDRANT_PORT`, `QDRANT_GRPC_PORT`, `QDRANT_API_KEY` | `localhost`, `6333`, `6334`, `""` | Vector database for RAG policy chunks |
| **Voice / STT** | `AUDIO_STORAGE_DIR` | `storage/audio` | Local directory inside container/host for audio binaries |
| | `MAX_AUDIO_FILE_SIZE_MB` | `50` | Maximum allowed upload size |
| | `WHISPER_MODEL_SIZE`, `WHISPER_DEVICE`, `WHISPER_COMPUTE_TYPE` | `base`, `cpu`, `int8` | Faster-Whisper transcription configuration |
| **LLM Simulation** | `GEMINI_API_KEY`, `GEMINI_DEFAULT_MODEL` | `""`, `gemini-3.8-flash` | Google Gemini API configuration |
| | `GROQ_API_KEY`, `GROQ_DEFAULT_MODEL` | `""`, `llama-3.3-70b-versatile` | Groq API configuration |
| **RAG Policies** | `POLICY_STORAGE_DIR`, `EMBEDDING_MODEL_NAME`, `QDRANT_POLICY_COLLECTION` | `storage/policies`, `sentence-transformers/all-MiniLM-L6-v2`, `voiceguard_policies` | Policy ingestion & vector retrieval config |
| **Celery & Retries** | `CELERY_TASK_ALWAYS_EAGER`, `USE_CELERY_QUEUE` | `true`, `false` (Docker sets `false`, `true`) | Switch between in-process eager mode and distributed Redis Celery queues |
| | `TRANSCRIPTION_WORKER_CONCURRENCY`, `SAFETY_WORKER_CONCURRENCY`, `INVARIANT_WORKER_CONCURRENCY`, `DLQ_WORKER_CONCURRENCY` | `4`, `8`, `16`, `2` | Per-queue worker concurrency |
| | `CELERY_MAX_RETRIES`, `CELERY_RETRY_BACKOFF_BASE_SECONDS`, `CELERY_RETRY_BACKOFF_MAX_SECONDS` | `3`, `2`, `60` | Exponential backoff retry limits |
| **Rate Limiting** | `RATE_LIMIT_ENABLED`, `RATE_LIMIT_REQUESTS_PER_MINUTE`, `RATE_LIMIT_BURST`, `RATE_LIMIT_UPLOAD_PER_MINUTE` | `true`, `600`, `120`, `180` | Hybrid Redis Lua + local token bucket limits |
| **Security & Retention** | `AUTH_ENABLED` | `true` | Require JWT Bearer auth on protected endpoints |
| | `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | *(dev default)*, `HS256`, `480` | **Must set unique >=32 char `JWT_SECRET_KEY` in production** |
| | `AUTH_BOOTSTRAP_ENABLED`, `AUTH_BOOTSTRAP_ADMIN_USERNAME`, `AUTH_BOOTSTRAP_ADMIN_PASSWORD` | `true`, `admin`, `...` | First-run admin bootstrap controls (disable in production after setup) |
| | `AUDIO_RETENTION_DAYS` | `30` | Default retention TTL before `/security/retention/purge` deletes files |
| | `LOG_REDACTION_ENABLED` | `true` | Enable automatic PII & secret masking filter on logs |

## Frontend Variables (`frontend/.env`)
- `VITE_API_BASE_URL`: Backend API v1 URL (`http://localhost:8000/api/v1`)
- `VITE_APP_NAME`: Application header title (`VoiceGuard AI`)
- `VITE_ENABLE_LIVE_TELEMETRY`: `true` / `false` toggle for live dashboard metrics
