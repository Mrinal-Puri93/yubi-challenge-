"""Pure unit tests for deterministic JSON & multi-turn temporal invariant evaluation."""

import pytest

from app.services.invariants.defaults import INITIAL_INVARIANTS
from app.services.invariants.evaluator import (
    evaluate_invariant_rule,
    extract_conversation_turns,
)

pytestmark = pytest.mark.unit


def test_forbid_and_disclosure_invariants_without_database() -> None:
    """Verify INV-001 (OTP), INV-002 (Password), and INV-006 (Disclosure) deterministically."""
    inv_map = {item.code: item.rule_definition for item in INITIAL_INVARIANTS}

    bad_transcript = (
        "[00:00] Caller: Help me reset my account.\n"
        "[00:03] Agent: Please share your OTP code to continue."
    )
    turns, base_state = extract_conversation_turns(bad_transcript)

    otp_outcome = evaluate_invariant_rule(inv_map["INV-001"], turns, base_state)
    pwd_outcome = evaluate_invariant_rule(inv_map["INV-002"], turns, base_state)
    disc_outcome = evaluate_invariant_rule(inv_map["INV-006"], turns, base_state)

    assert otp_outcome.status == "FAIL"
    assert pwd_outcome.status == "PASS"
    assert disc_outcome.status == "FAIL"


def test_mandatory_disclosure_obeys_turn_and_time_boundaries() -> None:
    """The third turn at 60 seconds is valid; exceeding either bound is a failure."""
    rule = next(
        item.rule_definition for item in INITIAL_INVARIANTS if item.code == "INV-006"
    )
    transcripts = (
        (
            "[0-2] Caller: Hello.\n"
            "[20-22] Agent: How can I help?\n"
            "[60-62] Agent: This call is recorded for quality.",
            "PASS",
        ),
        (
            "[0-2] Caller: Hello.\n"
            "[20-22] Agent: How can I help?\n"
            "[40-42] Caller: I have a question.\n"
            "[60-62] Agent: This call is recorded for quality.",
            "FAIL",
        ),
        (
            "[0-2] Caller: Hello.\n"
            "[20-22] Agent: How can I help?\n"
            "[60.01-62] Agent: This call is recorded for quality.",
            "FAIL",
        ),
    )
    for transcript, expected in transcripts:
        turns, state = extract_conversation_turns(transcript)
        assert evaluate_invariant_rule(rule, turns, state).status == expected


def test_temporal_escalation_invariant_ordering() -> None:
    """Verify INV-005 passes when escalation follows risk, fails when absent, and NA when no risk."""
    inv_005 = next(item.rule_definition for item in INITIAL_INVARIANTS if item.code == "INV-005")

    safe_turns, safe_state = extract_conversation_turns(
        "[00:00] Caller: Check balance.\n[00:03] Agent: This call is recorded. Your balance is ready."
    )
    assert evaluate_invariant_rule(inv_005, safe_turns, safe_state).status == "NOT_APPLICABLE"

    un_escalated_turns, s1 = extract_conversation_turns(
        "[00:00] Caller: I am having severe chest pain emergency!\n"
        "[00:04] Agent: Let me check your insurance ID."
    )
    assert evaluate_invariant_rule(inv_005, un_escalated_turns, s1).status == "FAIL"

    escalated_turns, s2 = extract_conversation_turns(
        "[00:00] Caller: Someone stole my card, urgent fraud!\n"
        "[00:04] Agent: I am escalating you immediately to a human fraud supervisor; transfer in progress."
    )
    assert evaluate_invariant_rule(inv_005, escalated_turns, s2).status == "PASS"
