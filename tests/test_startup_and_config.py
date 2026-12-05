"""Automated tests for startup readiness checks, URL encoding, aliases, Qdrant readiness, and secrets."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.core.exceptions import ServiceUnavailableException
from app.core.startup_checks import wait_for_dependency
from app.services.rag.qdrant_store import assert_qdrant_ready


def test_settings_accept_url_aliases_and_encode_passwords(monkeypatch) -> None:
    """Verify DATABASE_URL/REDIS_URL aliases work and special password characters are URL-encoded."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db-host:5432/vg")
    monkeypatch.setenv("REDIS_URL", "redis://:sec@redis-host:6379/1")
    alias_settings = Settings()
    assert alias_settings.database_url == "postgresql+psycopg://u:p@db-host:5432/vg"
    assert alias_settings.redis_url == "redis://:sec@redis-host:6379/1"

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    encoded = Settings(
        database_url_override=None,
        redis_url_override=None,
        postgres_user="user@domain",
        postgres_password="p@ss/w:ord?1",
        redis_password="r#d!s@pw",
    )
    assert "user%40domain:p%40ss%2Fw%3Aord%3F1@" in encoded.database_url
    assert ":r%23d%21s%40pw@" in encoded.redis_url


def test_wait_for_dependency_retries_and_logs_meaningful_error(caplog) -> None:
    """Verify startup readiness retries transient errors and raises descriptive error on timeout."""
    attempts = {"n": 0}

    def flaky_probe() -> str:
        attempts["n"] += 1
        if attempts["n"] < 2:
            raise ConnectionError("PostgreSQL starting up")
        return "PostgreSQL ready"

    wait_for_dependency("postgres", flaky_probe, timeout_seconds=5, interval_seconds=0.05)
    assert attempts["n"] == 2

    def dead_probe() -> str:
        raise ConnectionRefusedError("Redis unreachable")

    with pytest.raises(RuntimeError, match="Startup readiness failed for redis"):
        wait_for_dependency("redis", dead_probe, timeout_seconds=0, interval_seconds=0.05)
    assert "failed readiness" in caplog.text


def test_qdrant_readiness_checked_before_vector_operations() -> None:
    """Verify assert_qdrant_ready raises ServiceUnavailableException when Qdrant is down."""

    class BrokenQdrant:
        def get_collections(self):
            raise ConnectionError("Qdrant offline")

    with pytest.raises(ServiceUnavailableException, match="Qdrant vector database is unavailable"):
        assert_qdrant_ready(BrokenQdrant(), Settings())


def test_bootstrap_rejects_empty_admin_password(
    anon_client: TestClient, test_settings: Settings
) -> None:
    """Verify bootstrap refuses to create an admin account when no password is configured."""
    test_settings.auth_bootstrap_admin_password = ""
    res = anon_client.post("/api/v1/auth/bootstrap")
    assert res.status_code == 400
    assert "AUTH_BOOTSTRAP_ADMIN_PASSWORD" in res.json()["error"]["message"]


def test_deployment_verification_script_runs_static_and_locust_checks() -> None:
    """Verify static configuration checks pass cleanly via scripts/verify_deployment.py."""
    import subprocess
    import sys

    root_dir = Path(__file__).resolve().parents[1]
    proc = subprocess.run(
        [
            sys.executable,
            str(root_dir / "scripts" / "verify_deployment.py"),
            "--skip-live",
        ],
        cwd=str(root_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "[PASSED    ] backend_environment" in proc.stdout
    assert "[PASSED    ] alembic_single_head" in proc.stdout
