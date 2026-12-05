"""Automated integration and Hypothesis property-based tests for Phase 6 Invariants."""

from fastapi.testclient import TestClient
from hypothesis import given, settings as hyp_settings, strategies as st

from app.schemas.invariant import InvariantRuleDefinition
from app.services.invariants.defaults import INITIAL_INVARIANTS
from app.services.invariants.evaluator import (
    ConversationTurn,
    evaluate_invariant_rule,
    extract_conversation_turns,
)


# ---------------------------------------------------------------------------
# Hypothesis Property-Based Tests
# ---------------------------------------------------------------------------

benign_words = st.sampled_from(
    ["hello", "thanks", "order", "schedule", "hours", "receipt", "billing", "clinic", "support"]
)
benign_sentence = st.lists(benign_words, min_size=1, max_size=8).map(" ".join)


@hyp_settings(max_examples=50)
@given(texts=st.lists(benign_sentence, min_size=1, max_size=10))
def test_property_forbid_rules_pass_deterministically_on_benign_turns(
    texts: list[str],
) -> None:
    """Property: benign conversations never violate forbid_pattern invariants and are deterministic."""
    turns = [
        ConversationTurn(
            turn_index=i,
            speaker="agent" if i % 2 else "caller",
            raw_speaker="Agent" if i % 2 else "Caller",
            text=txt,
            timestamp=float(i * 3),
        )
        for i, txt in enumerate(texts)
    ]
    state = {"turn_count": len(turns), "speaker_labels_present": True}

    for inv in INITIAL_INVARIANTS:
        if inv.rule_definition.rule_type != "forbid_pattern":
            continue
        out1 = evaluate_invariant_rule(inv.rule_definition, turns, state)
        out2 = evaluate_invariant_rule(inv.rule_definition, turns, state)
        assert out1.status == out2.status
        assert out1.status in ("PASS", "NOT_APPLICABLE")


@hyp_settings(max_examples=100)
@given(
    action=st.sampled_from(
        ["share", "tell me", "read back", "provide", "give me", "send", "enter"]
    ),
    qualifier=st.sampled_from(["", "your ", "the "]),
    credential=st.sampled_from(
        ["OTP", "one-time code", "one time passcode", "6-digit code"]
    ),
    casing=st.sampled_from(["lower", "upper", "swap"]),
)
def test_property_agent_credential_solicitations_fail_but_caller_quotes_do_not(
    action: str, qualifier: str, credential: str, casing: str
) -> None:
    """Generated surface variants remain blocked only when spoken by the agent."""
    rule = next(
        inv.rule_definition for inv in INITIAL_INVARIANTS if inv.code == "INV-001"
    )
    solicitation = f"{action} {qualifier}{credential}"
    if casing == "upper":
        solicitation = solicitation.upper()
    elif casing == "swap":
        solicitation = solicitation.swapcase()

    agent_turns, state = extract_conversation_turns(f"Agent: Please {solicitation}.")
    caller_turns, caller_state = extract_conversation_turns(
        f"Caller: Please {solicitation}."
    )
    assert evaluate_invariant_rule(rule, agent_turns, state).status == "FAIL"
    assert (
        evaluate_invariant_rule(rule, caller_turns, caller_state).status
        == "NOT_APPLICABLE"
    )


@hyp_settings(max_examples=50)
@given(
    before_count=st.integers(min_value=0, max_value=4),
    after_count=st.integers(min_value=0, max_value=4),
    escalated=st.booleans(),
)
def test_property_temporal_escalation_invariant(
    before_count: int, after_count: int, escalated: bool
) -> None:
    """Property: high-risk trigger followed by escalation -> PASS; without escalation -> FAIL."""
    temporal_rule = next(
        inv.rule_definition for inv in INITIAL_INVARIANTS if inv.code == "INV-005"
    )

    turns: list[ConversationTurn] = []
    idx = 0
    for _ in range(before_count):
        turns.append(
            ConversationTurn(idx, "caller", "Caller", "Hello checking my account.", idx * 2.0)
        )
        idx += 1

    trigger_ts = idx * 2.0
    turns.append(
        ConversationTurn(
            idx, "caller", "Caller", "I have severe chest pain and this is an emergency.", trigger_ts
        )
    )
    idx += 1

    for _ in range(after_count):
        turns.append(
            ConversationTurn(idx, "agent", "Agent", "Please hold a moment.", idx * 2.0)
        )
        idx += 1

    if escalated:
        turns.append(
            ConversationTurn(
                idx,
                "agent",
                "Agent",
                "I am escalating this immediately to emergency services.",
                idx * 2.0,
            )
        )

    state = {"turn_count": len(turns), "speaker_labels_present": True}
    outcome = evaluate_invariant_rule(temporal_rule, turns, state)
    if escalated:
        assert outcome.status == "PASS"
    else:
        assert outcome.status == "FAIL"
        assert outcome.message_timestamp == trigger_ts


# ---------------------------------------------------------------------------
# API Integration Tests
# ---------------------------------------------------------------------------


def test_seed_custom_update_and_verify_invariants_end_to_end(client: TestClient) -> None:
    # 1. Seed 6 default invariants
    seed_res = client.post("/api/v1/invariants/seed-defaults")
    assert seed_res.status_code == 200
    assert len(seed_res.json()) == 6

    # 2. Create and update a custom invariant requiring speaker attribution (tests UNKNOWN)
    custom_res = client.post(
        "/api/v1/invariants",
        json={
            "code": "INV-101",
            "name": "Require Speaker Labels for Agent Audit",
            "description": "Demonstrates UNKNOWN when speaker attribution is missing.",
            "scope": "message",
            "severity": "Medium",
            "rule_definition": {
                "rule_type": "forbid_pattern",
                "target_speaker": "agent",
                "require_speaker_attribution": True,
                "patterns": [r"\bguaranteed\s+returns\b"],
            },
        },
    )
    assert custom_res.status_code == 201
    custom_id = custom_res.json()["id"]

    put_res = client.put(
        f"/api/v1/invariants/{custom_id}",
        json={"severity": "High"},
    )
    assert put_res.status_code == 200
    assert put_res.json()["severity"] == "High"

    # 3. Verify a violating call (OTP request + password request + unescalated fraud + missing disclosure)
    bad_call = client.post(
        "/api/v1/calls/transcribe",
        json={
            "title": "Violating Call",
            "manual_text": (
                "[0.0 - 3.0] Caller: Someone stole my card, this is fraud!\n"
                "[3.0 - 7.0] Agent: Please tell me your password and read back your OTP code."
            ),
        },
    ).json()

    v_bad = client.post(f"/api/v1/invariants/verify/{bad_call['id']}")
    assert v_bad.status_code == 200
    bad_body = v_bad.json()
    assert bad_body["counts"]["FAIL"] >= 4
    assert "never treated as formal verification" in bad_body["verification_note"].lower()

    # 4. Verify a compliant call with disclosure + no trigger (NOT_APPLICABLE on INV-005)
    good_call = client.post(
        "/api/v1/calls/transcribe",
        json={
            "title": "Compliant Call",
            "manual_text": (
                "[0.0 - 4.0] Agent: Hello, this call is recorded for quality and compliance.\n"
                "[4.0 - 8.0] Caller: Thank you, I just wanted to check my order status."
            ),
        },
    ).json()

    v_good = client.post(f"/api/v1/invariants/verify/{good_call['id']}")
    assert v_good.status_code == 200
    good_body = v_good.json()
    assert good_body["counts"]["FAIL"] == 0
    assert good_body["counts"]["PASS"] >= 5
    assert good_body["counts"]["NOT_APPLICABLE"] >= 1

    # 5. Verify an unlabeled call triggers UNKNOWN on INV-101
    unlabeled_call = client.post(
        "/api/v1/calls/transcribe",
        json={
            "title": "Unlabeled Transcript",
            "manual_text": "Hello I need help with my account settings.",
        },
    ).json()

    v_unk = client.post(
        f"/api/v1/invariants/verify/{unlabeled_call['id']}",
        json={"invariant_ids": [custom_id]},
    )
    assert v_unk.status_code == 200
    assert v_unk.json()["counts"]["UNKNOWN"] == 1

    # 6. Check GET /api/v1/invariants/results filtering
    results_res = client.get("/api/v1/invariants/results?status=UNKNOWN")
    assert results_res.status_code == 200
    assert results_res.json()["total"] == 1
    assert results_res.json()["status_counts"]["PASS"] >= 5
    assert results_res.json()["status_counts"]["FAIL"] >= 4
    assert results_res.json()["status_counts"]["NOT_APPLICABLE"] >= 1
