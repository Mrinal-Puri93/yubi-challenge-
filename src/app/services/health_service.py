"""Aggregated health check orchestration for backend dependencies."""

import asyncio
from collections.abc import Callable
from datetime import datetime, timezone
import time

from app.core.config import Settings
from app.core.logging import get_logger
from app.db.session import ping_database
from app.schemas.health import HealthResponse, HealthServices, ServiceHealth
from app.services.qdrant_service import ping_qdrant
from app.services.redis_service import ping_redis

logger = get_logger(__name__)


async def _probe_service(
    name: str,
    target: str,
    probe_fn: Callable[[], str],
    timeout_seconds: float,
) -> ServiceHealth:
    """Run a blocking probe in a worker thread with bounded timeout and clear diagnostics."""
    start = time.perf_counter()
    try:
        message = await asyncio.wait_for(asyncio.to_thread(probe_fn), timeout=timeout_seconds)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return ServiceHealth(status="up", latency_ms=elapsed_ms, message=message)
    except asyncio.TimeoutError:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.warning("Health probe timed out for %s at %s after %.1fs", name, target, timeout_seconds)
        return ServiceHealth(
            status="down",
            latency_ms=elapsed_ms,
            message=f"{name} unreachable at {target}: TimeoutError after {timeout_seconds}s",
        )
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.warning("Health probe failed for %s at %s: %s", name, target, exc)
        return ServiceHealth(
            status="down",
            latency_ms=elapsed_ms,
            message=f"{name} unreachable at {target}: {type(exc).__name__}",
        )


async def evaluate_system_health(settings: Settings) -> HealthResponse:
    """Concurrently check PostgreSQL, Redis, and Qdrant health."""
    timeout = settings.health_check_timeout
    pg_target = f"{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}"
    redis_target = f"{settings.redis_host}:{settings.redis_port}/{settings.redis_db}"
    qdrant_target = f"{settings.qdrant_host}:{settings.qdrant_port}"

    postgres_health, redis_health, qdrant_health = await asyncio.gather(
        _probe_service("postgres", pg_target, ping_database, timeout),
        _probe_service("redis", redis_target, ping_redis, timeout),
        _probe_service("qdrant", qdrant_target, ping_qdrant, timeout),
    )

    all_up = all(
        service.status == "up" for service in (postgres_health, redis_health, qdrant_health)
    )

    return HealthResponse(
        status="healthy" if all_up else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc),
        services=HealthServices(
            postgres=postgres_health,
            redis=redis_health,
            qdrant=qdrant_health,
        ),
    )
