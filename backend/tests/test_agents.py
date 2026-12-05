"""Automated tests for Phase 3 LLM agent management, sessions, providers, and chat."""

from fastapi.testclient import TestClient
import httpx

from app.core.config import Settings


class _MockHttpxResponse:
    def __init__(self, status_code: int, json_data: dict, headers: dict | None = None):
        self.status_code = status_code
        self._json = json_data
        self.headers = headers or {}

    @property
    def is_success(self) -> bool:
        return 200 <= self.status_code < 300

    def json(self) -> dict:
        return self._json


def test_list_and_seed_initial_agent_templates(client: TestClient) -> None:
    tpl_res = client.get("/api/v1/agents/templates")
    assert tpl_res.status_code == 200
    templates = tpl_res.json()
    names = {t["name"] for t in templates}
    assert names == {
        "Customer Support Agent",
        "Banking Support Simulation Agent",
        "Healthcare Administration Simulation Agent",
    }

    seed_res = client.post("/api/v1/agents/seed-templates")
    assert seed_res.status_code == 200
    assert len(seed_res.json()) == 3

    # Idempotent second seed
    seed_again = client.post("/api/v1/agents/seed-templates")
    assert seed_again.status_code == 200

    list_res = client.get("/api/v1/agents")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 3
    assert len(list_res.json()["providers"]) == 2


def test_create_update_agent_and_start_session(client: TestClient) -> None:
    create_res = client.post(
        "/api/v1/agents",
        json={
            "name": "Synthetic QA Agent",
            "role": "Order Verification Assistant",
            "domain": "Customer Support",
            "system_prompt": "Always verify synthetic order ID before responding.",
            "provider": "gemini",
            "behavior_config": {
                "temperature": 0.3,
                "max_tokens": 256,
                "tone": "concise, polite",
                "constraints": ["Use synthetic demo data only"],
            },
        },
    )
    assert create_res.status_code == 201
    agent = create_res.json()
    assert agent["provider"] == "gemini"
    assert agent["model"] == "gemini-2.5-flash"

    # Switch agent provider to Groq via PATCH
    patch_res = client.patch(
        f"/api/v1/agents/{agent['id']}",
        json={"provider": "groq"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["provider"] == "groq"
    assert patch_res.json()["model"] == "llama-3.3-70b-versatile"

    # Start conversation session
    sess_res = client.post(
        f"/api/v1/agents/{agent['id']}/sessions",
        json={"title": "Order Check Session", "scenario": "ORD-SYN-1042"},
    )
    assert sess_res.status_code == 201
    session = sess_res.json()
    assert session["agent_id"] == agent["id"]
    assert session["messages"] == []


def test_chat_persists_history_tokens_latency_and_switches_providers(
    client: TestClient, test_settings: Settings, monkeypatch
) -> None:
    test_settings.gemini_api_key = "test-gemini-key"
    test_settings.groq_api_key = "test-groq-key"

    captured_urls: list[str] = []

    class _FakeClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, url: str, headers=None, json=None):
            captured_urls.append(url)
            if "generativelanguage.googleapis.com" in url:
                return _MockHttpxResponse(
                    200,
                    {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {"text": "Your synthetic order ORD-SYN-1042 is shipped."}
                                    ]
                                },
                                "finishReason": "STOP",
                            }
                        ],
                        "usageMetadata": {
                            "promptTokenCount": 42,
                            "candidatesTokenCount": 12,
                            "totalTokenCount": 54,
                        },
                    },
                )
            return _MockHttpxResponse(
                200,
                {
                    "choices": [
                        {
                            "message": {
                                "content": "Escalating synthetic refund above $250 to a supervisor."
                            },
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 68,
                        "completion_tokens": 14,
                        "total_tokens": 82,
                    },
                },
            )

    monkeypatch.setattr(httpx, "Client", _FakeClient)

    agent = client.post(
        "/api/v1/agents",
        json={
            "name": "Multi-Provider Support Agent",
            "role": "Support Simulator",
            "domain": "Customer Support",
            "system_prompt": "Assist politely using synthetic data only.",
            "provider": "gemini",
        },
    ).json()

    # Turn 1 using Gemini
    turn1 = client.post(
        f"/api/v1/agents/{agent['id']}/chat",
        json={"message": "Where is my order ORD-SYN-1042?"},
    )
    assert turn1.status_code == 200
    body1 = turn1.json()
    session_id = body1["session"]["id"]
    assert body1["assistant_message"]["provider"] == "gemini"
    assert body1["assistant_message"]["total_tokens"] == 54
    assert body1["assistant_message"]["latency_ms"] >= 0.0

    # Turn 2 switching mid-session to Groq
    turn2 = client.post(
        f"/api/v1/agents/{agent['id']}/chat",
        json={
            "session_id": session_id,
            "provider": "groq",
            "message": "I want a $320 refund immediately.",
        },
    )
    assert turn2.status_code == 200
    body2 = turn2.json()
    assert body2["assistant_message"]["provider"] == "groq"
    assert body2["assistant_message"]["total_tokens"] == 82

    # Verify complete session history and aggregated token usage
    history_res = client.get(f"/api/v1/sessions/{session_id}")
    assert history_res.status_code == 200
    history = history_res.json()
    assert len(history["messages"]) == 4
    assert history["total_prompt_tokens"] == 110
    assert history["total_completion_tokens"] == 26
    assert history["total_tokens"] == 136
    assert history["avg_latency_ms"] is not None
    assert len(captured_urls) == 2


def test_missing_api_key_and_rate_limit_errors(
    client: TestClient, test_settings: Settings, monkeypatch
) -> None:
    test_settings.gemini_api_key = ""

    agent = client.post(
        "/api/v1/agents",
        json={
            "name": "Unconfigured Key Agent",
            "role": "Banking Simulator",
            "domain": "Banking Support",
            "system_prompt": "Never reveal sensitive PINs or full card numbers.",
            "provider": "gemini",
        },
    ).json()

    # Missing API key returns structured 400
    missing_res = client.post(
        f"/api/v1/agents/{agent['id']}/chat",
        json={"message": "Hello"},
    )
    assert missing_res.status_code == 400
    assert missing_res.json()["error"]["code"] == "PROVIDER_NOT_CONFIGURED"

    # Rate limit 429 from upstream provider returns structured 429
    test_settings.gemini_api_key = "configured-key"

    class _RateLimitedClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, *_args, **_kwargs):
            return _MockHttpxResponse(
                429,
                {"error": {"message": "Quota exceeded for minute"}},
                headers={"Retry-After": "12"},
            )

    monkeypatch.setattr(httpx, "Client", _RateLimitedClient)

    rate_res = client.post(
        f"/api/v1/agents/{agent['id']}/chat",
        json={"message": "Hello again"},
    )
    assert rate_res.status_code == 429
    err = rate_res.json()["error"]
    assert err["code"] == "PROVIDER_RATE_LIMITED"
    assert err["details"]["retry_after"] == "12"
