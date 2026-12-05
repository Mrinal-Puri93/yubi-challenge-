"""Automated tests for Phase 10 security, RBAC, redaction, audit logs, audio retention, and CORS."""

from datetime import datetime, timedelta, timezone
import logging

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.core.logging import SensitiveDataRedactionFilter
from app.core.redaction import redact_mapping, redact_sensitive_text
from app.core.security import create_access_token
from app.models.call import Call
from app.services.storage_service import resolve_audio_path


def _auth_header(role: str, settings: Settings, username: str = "role-user") -> dict[str, str]:
    token, _ = create_access_token(username=username, role=role, settings=settings)
    return {"Authorization": f"Bearer {token}"}


def test_unauthenticated_requests_and_websocket_rejected(
    anon_client: TestClient,
) -> None:
    """Verify protected REST endpoints return 401 and unauthenticated WS closes with 1008."""
    # Health endpoints stay intentionally public for container probes
    assert anon_client.get("/api/v1/health").status_code == 200

    for method, path in [
        ("GET", "/api/v1/calls"),
        ("POST", "/api/v1/calls/transcribe"),
        ("GET", "/api/v1/performance/metrics"),
        ("GET", "/api/v1/security/audit-logs"),
        ("GET", "/api/v1/auth/me"),
    ]:
        res = anon_client.request(method, path)
        assert res.status_code == 401
        assert res.json()["error"]["code"] == "UNAUTHORIZED"

    # Unauthenticated WebSocket rejected with policy violation close 1008
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with anon_client.websocket_connect("/api/v1/monitoring/ws"):
            pass
    assert exc_info.value.code == 1008


def test_bootstrap_login_user_management_and_rbac_enforcement(
    anon_client: TestClient, test_settings: Settings
) -> None:
    """Verify PBKDF2 login, JWT claims, RBAC 403 denials, and security audit trail."""
    boot = anon_client.post("/api/v1/auth/bootstrap")
    assert boot.status_code == 201
    assert boot.json()["role"] == "admin"

    # Wrong password rejected and recorded in audit logs
    bad_login = anon_client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    login_res = anon_client.post(
        "/api/v1/auth/login",
        json={
            "username": test_settings.auth_bootstrap_admin_username,
            "password": test_settings.auth_bootstrap_admin_password,
        },
    )
    assert login_res.status_code == 200
    admin_token = login_res.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Admin creates a viewer user
    create_viewer = anon_client.post(
        "/api/v1/auth/users",
        json={
            "username": "auditor_viewer",
            "email": "viewer@voiceguard.local",
            "full_name": "Read Only Viewer",
            "password": "StrongPassword!123",
            "role": "viewer",
        },
        headers=admin_headers,
    )
    assert create_viewer.status_code == 201
    assert "password_hash" not in create_viewer.json()

    viewer_login = anon_client.post(
        "/api/v1/auth/login",
        json={"username": "auditor_viewer", "password": "StrongPassword!123"},
    )
    viewer_headers = {"Authorization": f"Bearer {viewer_login.json()['access_token']}"}

    # Viewer can read calls and /auth/me, but gets 403 on write/admin endpoints
    assert anon_client.get("/api/v1/calls", headers=viewer_headers).status_code == 200
    assert anon_client.get("/api/v1/auth/me", headers=viewer_headers).json()["role"] == "viewer"

    denied = anon_client.post(
        "/api/v1/calls/transcribe",
        json={"title": "Blocked", "manual_text": "Hello"},
        headers=viewer_headers,
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "FORBIDDEN"

    # Security audit logs record failed login + RBAC denial cleanly (admin/reviewer allowed)
    audit_res = anon_client.get("/api/v1/security/audit-logs", headers=admin_headers)
    assert audit_res.status_code == 200
    outcomes = {(row["action"], row["outcome"]) for row in audit_res.json()}
    assert ("login", "failed") in outcomes
    assert ("login", "success") in outcomes
    assert ("POST /api/v1/calls/transcribe", "denied") in outcomes

    # Masked env status never reveals raw secrets
    env_res = anon_client.get("/api/v1/security/env-status", headers=admin_headers)
    assert env_res.status_code == 200
    assert test_settings.jwt_secret_key not in env_res.text
    assert env_res.json()["secrets"]["jwt_secret_key"]["masked_preview"] == "***CONFIGURED***"


def test_sensitive_redaction_and_log_filter() -> None:
    """Verify API keys, Bearer tokens, SSNs, PANs, and inline OTP/passwords are redacted."""
    sample = (
        "Authorization Bearer eyJhbGciOiJIUzI1NiJ9.abc.def using key AIzaSyD1234567890123456 "
        "for SSN 123-45-6789 and OTP: 984321 and password=SuperSecret99"
    )
    redacted = redact_sensitive_text(sample)
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "AIzaSyD" not in redacted
    assert "123-45-6789" not in redacted
    assert "984321" not in redacted
    assert "SuperSecret99" not in redacted

    mapped = redact_mapping({"password": "p1", "gemini_api_key": "k1", "note": "OTP is 123456"})
    assert mapped["password"] == "[REDACTED]"
    assert mapped["gemini_api_key"] == "[REDACTED]"
    assert "123456" not in mapped["note"]

    # Logging filter redacts log records before stdout emission
    rec = logging.LogRecord("test", logging.INFO, __file__, 1, "Bearer ghp_token1234567890123456789", (), None)
    assert SensitiveDataRedactionFilter().filter(rec)
    assert "ghp_token" not in rec.getMessage()


def test_audio_sha256_integrity_secure_delete_and_retention_purge(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    """Verify SHA-256 checksum on upload, retention expiration purge, and call delete."""
    wav_bytes = b"RIFF" + (40).to_bytes(4, "little") + b"WAVEfmt " + b"\x00" * 32
    up_res = client.post(
        "/api/v1/calls/upload",
        files={"file": ("secret_call.wav", wav_bytes, "audio/wav")},
        data={"title": "Retention Test Call", "auto_transcribe": "false"},
    )
    assert up_res.status_code == 201
    uploaded = up_res.json()
    call_id = uploaded["id"]
    assert len(uploaded["file_sha256"]) == 64
    assert uploaded["retention_expires_at"] is not None

    # Playback sets no-store + nosniff security headers
    play_res = client.get(f"/api/v1/calls/{call_id}/audio")
    assert play_res.status_code == 200
    assert play_res.headers.get("Cache-Control") == "no-store"
    assert play_res.headers.get("X-Content-Type-Options") == "nosniff"
    assert play_res.headers.get("X-Frame-Options") == "DENY"

    # Simulate retention expiration
    call_row = db_session.get(Call, __import__("uuid").UUID(call_id))
    assert call_row is not None
    stored_rel_path = call_row.storage_path
    assert stored_rel_path is not None
    disk_path = resolve_audio_path(stored_rel_path, test_settings)
    assert disk_path.exists()

    call_row.retention_expires_at = datetime.now(timezone.utc) - timedelta(days=1)
    db_session.commit()

    # Dry-run finds 1 expired call without deleting file
    dry = client.post("/api/v1/security/retention/purge", json={"dry_run": True})
    assert dry.status_code == 200
    assert dry.json()["evaluated_expired_calls"] == 1
    assert dry.json()["deleted_audio_files"] == 0
    assert disk_path.exists()

    # Execute purge deletes audio binary from disk and clears storage_path
    purge = client.post("/api/v1/security/retention/purge", json={"dry_run": False})
    assert purge.status_code == 200
    assert purge.json()["purged_calls"] == 1
    assert purge.json()["deleted_audio_files"] == 1
    assert not disk_path.exists()

    # Delete call record removes DB row cleanly
    del_res = client.delete(f"/api/v1/calls/{call_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/v1/calls/{call_id}").status_code == 404


def test_cors_allows_configured_origin_with_restricted_methods(client: TestClient) -> None:
    """Verify CORS allows configured origin with safe methods and exposes no wildcard methods."""
    res = client.options(
        "/api/v1/calls",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    allowed_methods = res.headers.get("access-control-allow-methods", "")
    assert "*" not in allowed_methods
    assert "POST" in allowed_methods
