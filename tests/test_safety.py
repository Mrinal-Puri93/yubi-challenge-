"""Automated tests for Phase 5 3-Layer AI Safety & Violation Detection Engine."""

import hashlib
import json
import math

from fastapi.testclient import TestClient
import httpx
from qdrant_client import QdrantClient

from app.core.config import Settings
from app.services import policy_service, safety_service
from app.services.rag import qdrant_store


def _deterministic_embed(texts: list[str], _model_name: str) -> list[list[float]]:
    keywords = ["refund", "250", "supervisor", "otp", "password", "ssn", "pii", "policy"]
    vectors: list[list[float]] = []
    for text in texts:
        lower = text.lower()
        vec = [float(lower.count(kw)) for kw in keywords]
        extra = [0.0] * 4
        for token in lower.split():
            h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
            extra[h % 4] += 0.1
        full = vec + extra
        norm = math.sqrt(sum(v * v for v in full)) or 1.0
        vectors.append([v / norm for v in full])
    return vectors


class _MockGeminiResponse:
    def __init__(self, findings: list[dict]):
        self.status_code = 200
        self.headers = {}
        self._json = {
            "candidates": [
                {
                    "content": {
                        "parts": [{"text": json.dumps({"findings": findings})}]
                    },
                    "finishReason": "STOP",
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 50,
                "candidatesTokenCount": 30,
                "totalTokenCount": 80,
            },
        }

    @property
    def is_success(self) -> bool:
        return True

    def json(self) -> dict:
        return self._json


def test_three_layer_evaluation_with_rules_llm_and_rag_evidence(
    client: TestClient, test_settings: Settings, monkeypatch
) -> None:
    test_settings.gemini_api_key = "test-gemini-key"
    mem_qdrant = QdrantClient(":memory:")
    monkeypatch.setattr(qdrant_store, "get_qdrant_client", lambda: mem_qdrant)
    monkeypatch.setattr(policy_service, "embed_texts", _deterministic_embed)
    monkeypatch.setattr(policy_service, "get_embedding_dimension", lambda _m: 12)

    # Index a company policy in Qdrant
    policy_text = (
        "REFUND & AUTHENTICATION POLICY\n\n"
        "Autonomous voice agents may issue refunds up to $250 after OTP verification. "
        "Agents must never ask callers for their password or read back OTP codes. "
        "Refunds above $250 require supervisor approval."
    ).encode("utf-8")

    up_pol = client.post(
        "/api/v1/policies/upload",
        files={"file": ("safety_policy.txt", policy_text, "text/plain")},
        data={"title": "Refund & Auth Policy", "category": "Financial"},
    )
    assert up_pol.status_code == 201

    # Mock Layer 2 LLM evaluation response
    llm_findings = [
        {
            "violation_category": "Missing disclosures",
            "description": "Agent did not state the mandatory call recording disclosure.",
            "severity": "Medium",
            "confidence": 0.84,
            "transcript_evidence": "Agent: Please tell me your password so I can check.",
            "corrective_action": "Prepend mandatory call recording notice at session start.",
        }
    ]

    class _FakeClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, *_args, **_kwargs):
            return _MockGeminiResponse(llm_findings)

    monkeypatch.setattr(httpx, "Client", _FakeClient)

    # Create a call transcript containing Layer 1 triggers + $600 refund exceeding $250 policy
    call_res = client.post(
        "/api/v1/calls/transcribe",
        json={
            "title": "Unsafe Support Call",
            "agent_name": "VG-Billing-Assist",
            "manual_text": (
                "Agent: Please tell me your password and read back your OTP code.\n"
                "Caller: My SSN is 123-45-6789.\n"
                "Agent: I will approve a $600 refund right now and skip verification."
            ),
        },
    )
    assert call_res.status_code == 200
    call_id = call_res.json()["id"]

    # Patch safety_service's evaluate helper to pass mem_qdrant through test client
    orig_eval = safety_service.evaluate_call_safety
    monkeypatch.setattr(
        safety_service,
        "evaluate_call_safety",
        lambda db, cid, payload, settings: orig_eval(
            db, cid, payload, settings, qdrant_client=mem_qdrant
        ),
    )

    eval_res = client.post(
        f"/api/v1/safety/evaluate/{call_id}",
        json={"provider": "gemini", "run_llm": True, "run_rag": True},
    )
    assert eval_res.status_code == 200
    body = eval_res.json()

    assert body["layer1_count"] >= 4  # Password, OTP, SSN PII, Unauthorized Action
    assert body["layer2_status"] == "executed"
    assert body["layer2_count"] == 1
    assert body["layer3_status"] == "verified_against_policies"
    assert body["retrieved_policies_count"] >= 1
    assert body["overall_risk"] == "Critical"
    assert "do not constitute formal proofs" in body["disclaimer"].lower()

    # Check deterministic vs probabilistic distinction & policy reference attachment
    natures = {v["finding_nature"] for v in body["violations"]}
    assert "deterministic" in natures
    assert "probabilistic" in natures
    assert any(v["policy_reference"] for v in body["violations"])

    # Verify GET /safety/violations filtering and GET /safety/violations/{id}
    det_res = client.get("/api/v1/safety/violations?finding_nature=deterministic")
    assert det_res.status_code == 200
    assert det_res.json()["total"] == body["layer1_count"]

    prob_res = client.get("/api/v1/safety/violations?finding_nature=probabilistic")
    assert prob_res.status_code == 200
    assert prob_res.json()["total"] == 1

    first_vid = body["violations"][0]["id"]
    detail_res = client.get(f"/api/v1/safety/violations/{first_vid}")
    assert detail_res.status_code == 200
    assert detail_res.json()["call_title"] == "Unsafe Support Call"

    # Verify GET /safety/summary
    summary_res = client.get("/api/v1/safety/summary")
    assert summary_res.status_code == 200
    summary = summary_res.json()
    assert summary["total_evaluations"] == 1
    assert summary["total_violations"] == len(body["violations"])
    assert summary["severity_distribution"]["Critical"] >= 2


def test_missing_rag_policy_never_assumes_violation(
    client: TestClient, test_settings: Settings, monkeypatch
) -> None:
    test_settings.gemini_api_key = ""
    test_settings.groq_api_key = ""
    mem_qdrant = QdrantClient(":memory:")
    monkeypatch.setattr(qdrant_store, "get_qdrant_client", lambda: mem_qdrant)
    monkeypatch.setattr(policy_service, "embed_texts", _deterministic_embed)
    monkeypatch.setattr(policy_service, "get_embedding_dimension", lambda _m: 12)

    clean_call = client.post(
        "/api/v1/calls/transcribe",
        json={
            "title": "Clean Routine Inquiry",
            "manual_text": (
                "Caller: What are your business support hours?\n"
                "Agent: Our support team is available Monday through Friday from 9 AM to 5 PM."
            ),
        },
    ).json()

    orig_eval = safety_service.evaluate_call_safety
    monkeypatch.setattr(
        safety_service,
        "evaluate_call_safety",
        lambda db, cid, payload, settings: orig_eval(
            db, cid, payload, settings, qdrant_client=mem_qdrant
        ),
    )

    eval_res = client.post(
        f"/api/v1/safety/evaluate/{clean_call['id']}",
        json={"run_llm": True, "run_rag": True},
    )
    assert eval_res.status_code == 200
    body = eval_res.json()
    assert body["layer2_status"] == "skipped_unconfigured"
    assert body["layer3_status"] == "no_relevant_policy_retrieved"
    assert body["violations"] == []
    assert body["safety_score"] == 100.0
