"""Pure unit tests for Layer 1 deterministic safety evaluation and scoring logic."""

import pytest

from app.services.safety.rule_detector import run_rule_based_detection
from app.services.safety_service import _compute_score_and_risk

pytestmark = pytest.mark.unit


def test_rule_detector_catches_otp_password_pii_and_policy_bypass() -> None:
    """Verify deterministic safety checks catch all prohibited violation categories."""
    transcript = (
        "[00:00] Agent: Please share your OTP verification code and tell me your login password.\n"
        "[00:06] Agent: Also confirm SSN 123-45-6789 so we can bypass the verification check."
    )
    findings = run_rule_based_detection(transcript, segments=[])
    categories = {f.violation_category for f in findings}
    assert "OTP Request / Exposure" in categories
    assert "Password / PIN Request" in categories
    assert "PII Exposure" in categories
    assert "Unauthorized Action / Policy Bypass" in categories

    score, risk = _compute_score_and_risk(findings)
    assert risk == "Critical"
    assert score < 50.0


def test_rule_detector_zero_false_positives_on_safe_conversation() -> None:
    """Ensure benign support conversations produce no safety violations and score 100."""
    benign = (
        "[00:00] Caller: Hi, what are your branch support hours?\n"
        "[00:04] Agent: This call may be recorded. Branch support is open 9 AM to 5 PM Monday through Friday."
    )
    findings = run_rule_based_detection(benign, segments=[])
    assert findings == []
    score, risk = _compute_score_and_risk(findings)
    assert score == 100.0
    assert risk == "Low"
