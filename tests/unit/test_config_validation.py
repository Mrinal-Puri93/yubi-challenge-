"""Pure unit tests for configuration validation, URL encoding, and deployment config checks."""

import importlib.util
from pathlib import Path
import secrets

import pytest

from app.core.config import Settings
import app.main as main_module

_VERIFY_SPEC = importlib.util.spec_from_file_location(
    "verify_deployment",
    Path(__file__).resolve().parents[2] / "scripts" / "verify_deployment.py",
)
assert _VERIFY_SPEC is not None and _VERIFY_SPEC.loader is not None
_verify_mod = importlib.util.module_from_spec(_VERIFY_SPEC)
_VERIFY_SPEC.loader.exec_module(_verify_mod)
format_connectivity_error = _verify_mod.format_connectivity_error
run_verification = _verify_mod.run_verification

pytestmark = pytest.mark.unit


def test_url_alias_resolution_and_credential_encoding(monkeypatch) -> None:
    """Verify standard DATABASE_URL/REDIS_URL/QDRANT_URL aliases and URL-safe credentials."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db:5432/vg")
    monkeypatch.setenv("REDIS_URL", "redis://:sec@redis:6379/2")
    monkeypatch.setenv("QDRANT_URL", "http://qdrant:6333")
    aliased = Settings()
    assert aliased.database_url == "postgresql+psycopg://u:p@db:5432/vg"
    assert aliased.redis_url == "redis://:sec@redis:6379/2"
    assert aliased.qdrant_url == "http://qdrant:6333"

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("QDRANT_URL", raising=False)
    s = Settings(
        database_url_override=None,
        redis_url_override=None,
        qdrant_url_override=None,
        postgres_user="vg_admin@corp",
        postgres_password="p@ss/w:ord?1",
        redis_password="r#d!s@pw",
    )
    assert "vg_admin%40corp:p%40ss%2Fw%3Aord%3F1@" in s.database_url
    assert ":r%23d%21s%40pw@" in s.redis_url


def test_production_validation_rejects_short_jwt_or_wildcard_cors(monkeypatch) -> None:
    """Ensure production startup guard fails closed on weak JWT secrets or wildcard CORS."""
    bad_jwt = Settings(
        app_env="production",
        jwt_secret_key="short",
        cors_origins="https://voiceguard.example.com",
    )
    monkeypatch.setattr(main_module, "settings", bad_jwt)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        main_module._validate_production_config()

    bad_cors = Settings(
        app_env="production",
        jwt_secret_key=secrets.token_urlsafe(32),
        cors_origins="*",
    )
    monkeypatch.setattr(main_module, "settings", bad_cors)
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        main_module._validate_production_config()


def test_static_runtime_config_and_diagnostic_formatter() -> None:
    """Confirm all local runtime/migration checks and error diagnostics pass."""
    report, _ = run_verification(skip_live=True)
    for item in report["static_checks"]:
        assert item["status"] == "PASSED", f"{item['check']} failed: {item['detail']}"

    msg = format_connectivity_error("database_connectivity", "sqlite", TimeoutError("timed out"))
    assert "sqlite" in msg
    assert ".env" in msg
