"""Pure unit tests for API error envelopes, health probe diagnostics, redaction, and rate limiting."""

import pytest

from app.core.config import Settings
from app.core.exceptions import (
    AppException,
    BadRequestException,
    NotFoundException,
    ServiceUnavailableException,
)
from app.core.rate_limiter import RateLimiter
from app.core.redaction import redact_mapping, redact_sensitive_text
from app.services.health_service import evaluate_system_health

pytestmark = pytest.mark.unit


def test_exception_metadata_structure() -> None:
    """Verify structured error codes and HTTP statuses across custom exception classes."""
    assert NotFoundException("Missing call").status_code == 404
    assert NotFoundException("Missing call").code == "NOT_FOUND"
    assert BadRequestException("Invalid WAV").status_code == 400
    assert BadRequestException("Invalid WAV").code == "BAD_REQUEST"
    assert ServiceUnavailableException("Qdrant down").status_code == 503
    assert AppException("Rate limit", code="RATE_LIMIT", status_code=429).status_code == 429


@pytest.mark.asyncio
async def test_health_evaluation_checks_real_dependencies_and_reports_targets(
    monkeypatch,
) -> None:
    """Verify evaluate_system_health probes Postgres, Redis, and Qdrant and reports target hosts."""
    import app.services.health_service as hs

    cfg = Settings(
        postgres_host="pg.internal",
        postgres_port=5432,
        postgres_db="vg",
        redis_host="redis.internal",
        redis_port=6379,
        qdrant_host="qdrant.internal",
        qdrant_port=6333,
        health_check_timeout=0.5,
    )

    monkeypatch.setattr(hs, "ping_database", lambda: "PostgreSQL OK")
    monkeypatch.setattr(hs, "ping_redis", lambda: "Redis OK")
    monkeypatch.setattr(hs, "ping_qdrant", lambda: (_ for _ in ()).throw(ConnectionError("refused")))

    res = await evaluate_system_health(cfg)
    assert res.status == "degraded"
    assert res.services.postgres.status == "up"
    assert res.services.redis.status == "up"
    assert res.services.qdrant.status == "down"
    assert "qdrant.internal:6333" in res.services.qdrant.message


def test_rate_limiter_token_bucket_and_redaction() -> None:
    """Verify local token bucket bursts accurately and PII/secrets redact cleanly."""
    limiter = RateLimiter()
    cfg = Settings(
        rate_limit_enabled=True,
        rate_limit_burst=2,
        rate_limit_requests_per_minute=1,
        redis_host="127.0.0.1",
        redis_port=63999,
    )
    # Mark Redis down to exercise isolated in-memory path quickly
    limiter._redis_healthy = False
    limiter._redis_retry_after_ts = 9e12

    d1 = limiter.check("u1", "api", cfg)
    d2 = limiter.check("u1", "api", cfg)
    d3 = limiter.check("u1", "api", cfg)
    assert d1.allowed and d2.allowed
    assert not d3.allowed
    assert d3.retry_after_seconds >= 1

    redacted = redact_sensitive_text("Bearer tok_abcdefghijklmno SSN 123-45-6789 OTP: 654321")
    assert "tok_abcdefghijklmno" not in redacted
    assert "123-45-6789" not in redacted
    assert "654321" not in redacted
    assert redact_mapping({"api_key": "secret123"})["api_key"] == "[REDACTED]"
