# Deployment & Backup Guide

## 1. Production Deployment (Docker Compose)

1. Copy `.env.example` to `.env` and set **mandatory production secrets**:
   ```bash
   cp .env.example .env
   ```
   Required in `.env`:
   - `APP_ENV=production`
   - `JWT_SECRET_KEY` (unique random string >= 32 chars, e.g. `openssl rand -hex 32`)
   - `POSTGRES_PASSWORD` & `REDIS_PASSWORD` (strong unique credentials)
   - `CORS_ORIGINS` (exact HTTPS domain, e.g. `https://voiceguard.example.com`; wildcard `*` is rejected in production)
   - `AUTH_BOOTSTRAP_ENABLED=false` (after creating the initial admin user)

2. Build & start full stack with production hardening overlay (`docker-compose.prod.yml`):
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
   ```
   Services launched:
   - `postgres`, `redis` (with `--requirepass` + AOF), `qdrant`
   - `backend` (runs `alembic upgrade head`, launches multi-worker Uvicorn)
   - `worker-transcription`, `worker-safety`, `worker-invariants`, `worker-dlq`
   - `frontend` (Nginx serving Vite JS bundle with security headers)

3. Verify readiness:
   ```bash
   curl -f http://localhost:8000/api/v1/health/ready
   ```

4. Optional Locust distributed load test profile:
   ```bash
   docker compose --profile loadtest up locust
   ```

---

## 2. Database Migrations

Apply all migrations:
```bash
docker compose exec backend alembic upgrade head
```

Check current revision / history:
```bash
docker compose exec backend alembic current
docker compose exec backend alembic history
```

---

## 3. Backup & Disaster Recovery

### PostgreSQL Backup & Restore
```bash
# Compressed backup
docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" > backup_voiceguard_$(date +%Y%m%d_%H%M%S).dump

# Restore into target database
docker compose exec -T postgres pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists < backup_voiceguard.dump
```

### Qdrant Snapshot Backup
```bash
curl -X POST "http://localhost:6333/collections/voiceguard_policies/snapshots"
# Download listed snapshot from /collections/voiceguard_policies/snapshots/<snapshot_name>
```

### Redis Persistence Backup
Redis is configured with `--appendonly yes`. Archive the `redis_data` Docker volume (`appendonlydir/` / `dump.rdb`).

### Audio & Policy Storage + Retention Cleanup
- Shared backend/transcription volume `shared_storage` (`/app/storage`) holds uploaded audio and policy documents. Include it in daily filesystem snapshots.
- Purge expired audio binaries & redact expired records per `AUDIO_RETENTION_DAYS`:
  ```bash
  curl -X POST http://localhost:8000/api/v1/security/retention/purge \
    -H "Authorization: Bearer $ADMIN_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{"dry_run": false}'
  ```
