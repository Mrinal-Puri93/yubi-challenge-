"""Automated tests for global exception handling and request ID tracking."""

from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.core.exceptions import NotFoundException
from app.main import app


def test_not_found_http_exception_format(client: TestClient) -> None:
    response = client.get("/api/v1/nonexistent-route", headers={"X-Request-ID": "req-test-404"})
    assert response.status_code == 404
    assert response.headers["X-Request-ID"] == "req-test-404"

    payload = response.json()
    assert payload["error"]["code"] == "HTTP_404"
    assert payload["error"]["request_id"] == "req-test-404"


def test_custom_app_exception_format(client: TestClient) -> None:
    test_router = APIRouter()

    @test_router.get("/__test_not_found")
    async def trigger_not_found() -> None:
        raise NotFoundException("Voice profile missing", details={"id": "vp-1"})

    app.include_router(test_router)
    try:
        response = client.get("/__test_not_found")
        assert response.status_code == 404
        payload = response.json()
        assert payload["error"]["code"] == "NOT_FOUND"
        assert payload["error"]["message"] == "Voice profile missing"
        assert payload["error"]["details"] == {"id": "vp-1"}
    finally:
        app.router.routes = [r for r in app.router.routes if getattr(r, "path", "") != "/__test_not_found"]
