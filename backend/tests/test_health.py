"""Automated tests for health and readiness endpoints."""

from fastapi.testclient import TestClient

from app.services import health_service


def test_root_metadata(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "VoiceGuard AI"
    assert payload["health"] == "/api/v1/health"
    assert "X-Request-ID" in response.headers


def test_health_all_services_up(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(health_service, "ping_database", lambda: "PostgreSQL ok")
    monkeypatch.setattr(health_service, "ping_redis", lambda: "Redis ok")
    monkeypatch.setattr(health_service, "ping_qdrant", lambda: "Qdrant ok")

    response = client.get("/api/v1/health")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["service"] == "VoiceGuard AI"
    assert payload["services"]["postgres"]["status"] == "up"
    assert payload["services"]["redis"]["status"] == "up"
    assert payload["services"]["qdrant"]["status"] == "up"


def test_health_degraded_when_dependency_fails(client: TestClient, monkeypatch) -> None:
    def fail_db() -> str:
        raise ConnectionError("db offline")

    monkeypatch.setattr(health_service, "ping_database", fail_db)
    monkeypatch.setattr(health_service, "ping_redis", lambda: "Redis ok")
    monkeypatch.setattr(health_service, "ping_qdrant", lambda: "Qdrant ok")

    response = client.get("/api/v1/health")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["services"]["postgres"]["status"] == "down"
    assert payload["services"]["redis"]["status"] == "up"
    assert payload["services"]["qdrant"]["status"] == "up"


def test_readiness_returns_200_when_healthy(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(health_service, "ping_database", lambda: "PostgreSQL ok")
    monkeypatch.setattr(health_service, "ping_redis", lambda: "Redis ok")
    monkeypatch.setattr(health_service, "ping_qdrant", lambda: "Qdrant ok")

    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_readiness_returns_503_when_degraded(client: TestClient, monkeypatch) -> None:
    def fail_qdrant() -> str:
        raise TimeoutError("qdrant timeout")

    monkeypatch.setattr(health_service, "ping_database", lambda: "PostgreSQL ok")
    monkeypatch.setattr(health_service, "ping_redis", lambda: "Redis ok")
    monkeypatch.setattr(health_service, "ping_qdrant", fail_qdrant)

    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    payload = response.json()
    assert payload["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert "qdrant" in payload["error"]["details"]["unavailable_services"]
