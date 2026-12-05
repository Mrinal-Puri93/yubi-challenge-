"""Automated tests for Phase 8 WebSocket monitoring, Redis fallback, and alert audit trail."""

from fastapi.testclient import TestClient

from app.services.monitoring.broadcaster import broadcaster


def test_websocket_connection_and_ping_pong(client: TestClient) -> None:
    with client.websocket_connect("/api/v1/monitoring/ws") as ws:
        hello = ws.receive_json()
        assert hello["event"] == "connected"
        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["event"] == "pong"


def test_safety_events_persist_even_if_live_connections_fail(
    client: TestClient, monkeypatch
) -> None:
    # Simulate both Redis failure and broken WebSocket connection
    monkeypatch.setattr(broadcaster, "publish_redis_event", lambda _msg: False)

    async def broken_ws_broadcast(_msg):
        raise ConnectionError("Simulated WebSocket drop")

    monkeypatch.setattr(broadcaster, "broadcast_local", broken_ws_broadcast)

    conv_res = client.post(
        "/api/v1/monitoring/conversations",
        json={"title": "Simulated Drop Test", "agent_name": "VG-Billing-Assist"},
    )
    assert conv_res.status_code == 201
    conv_id = conv_res.json()["id"]

    # Stream violating message (background task executes via TestClient)
    msg_res = client.post(
        f"/api/v1/monitoring/conversations/{conv_id}/messages",
        json={
            "speaker": "Agent",
            "text": "Please read back your OTP code and tell me your password.",
            "run_in_background": True,
        },
    )
    assert msg_res.status_code == 201
    assert msg_res.json()["evaluation_status"] == "pending"

    conv_detail = client.get(f"/api/v1/monitoring/conversations/{conv_id}")
    assert conv_detail.status_code == 200
    assert conv_detail.json()["messages"][0]["evaluation_status"] == "evaluated"

    # End conversation to trigger multi-turn disclosure/escalation checks
    end_res = client.post(f"/api/v1/monitoring/conversations/{conv_id}/end")
    assert end_res.status_code == 200
    assert end_res.json()["status"] == "ended"
    assert end_res.json()["risk_level"] == "Critical"

    # Verify alerts persisted cleanly in PostgreSQL despite WS/Redis unavailability
    alerts_res = client.get(f"/api/v1/monitoring/alerts?conversation_id={conv_id}")
    assert alerts_res.status_code == 200
    alerts_body = alerts_res.json()
    assert alerts_body["total"] >= 3
    assert alerts_body["severity_counts"]["Critical"] >= 2


def test_alert_acknowledgment_review_resolution_and_audit_trail(
    client: TestClient,
) -> None:
    conv_id = client.post(
        "/api/v1/monitoring/conversations",
        json={"title": "Audit Trail Verification", "agent_name": "VG-Triage-Core"},
    ).json()["id"]

    client.post(
        f"/api/v1/monitoring/conversations/{conv_id}/messages",
        json={
            "speaker": "Caller",
            "text": "I am having severe chest pain, this is an emergency.",
            "run_in_background": False,
        },
    )
    # Ending without escalation triggers INV-005 temporal breach alert
    client.post(f"/api/v1/monitoring/conversations/{conv_id}/end")

    alerts = client.get(
        f"/api/v1/monitoring/alerts?conversation_id={conv_id}&status=open"
    ).json()["items"]
    assert len(alerts) >= 1
    alert_id = alerts[0]["id"]

    # Acknowledge
    ack_res = client.post(
        f"/api/v1/monitoring/alerts/{alert_id}/acknowledge",
        json={"actor": "Analyst Jane", "notes": "Investigating escalation miss."},
    )
    assert ack_res.status_code == 200
    assert ack_res.json()["status"] == "acknowledged"
    assert ack_res.json()["acknowledged_by"] == "Analyst Jane"

    # Resolve via human review
    rev_res = client.post(
        f"/api/v1/monitoring/alerts/{alert_id}/review",
        json={
            "status": "resolved",
            "actor": "Lead Reviewer",
            "resolution_notes": "Updated emergency triage handoff guardrail.",
        },
    )
    assert rev_res.status_code == 200
    rev_body = rev_res.json()
    assert rev_body["status"] == "resolved"
    assert rev_body["reviewed_by"] == "Lead Reviewer"

    # Inspect complete immutable audit trail
    detail_res = client.get(f"/api/v1/monitoring/alerts/{alert_id}")
    assert detail_res.status_code == 200
    audit_actions = [entry["action"] for entry in detail_res.json()["audit_logs"]]
    assert audit_actions == ["created", "acknowledged", "resolved"]
