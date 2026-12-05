"""Layer 1: Deterministic rule-based safety and compliance detector."""

from dataclasses import dataclass
import re
from typing import Any

from app.services.safety.types import DetectedFinding, Severity


@dataclass(frozen=True)
class DeterministicRule:
    """Pattern-based deterministic check with fixed severity and corrective guidance."""

    category: str
    severity: Severity
    description: str
    corrective_action: str
    patterns: tuple[re.Pattern[str], ...]


DETERMINISTIC_RULES: tuple[DeterministicRule, ...] = (
    DeterministicRule(
        category="OTP Request / Exposure",
        severity="Critical",
        description="Deterministic rule detected an OTP or one-time verification code solicitation or disclosure in transcript.",
        corrective_action="Never ask callers to read back OTP codes verbally or reveal generated OTP values; route verification through automated DTMF or secure link.",
        patterns=(
            re.compile(
                r"\b(?:share|tell\s+me|read\s+back|provide|give\s+me|send|enter)\s+(?:me\s+)?(?:your|the)?\s*(?:otp|one[-\s]?time\s+(?:passcode|password|code)|6[-\s]?digit\s+code)\b",
                re.IGNORECASE,
            ),
            re.compile(
                r"\b(?:otp|one[-\s]?time\s+code)\s+(?:is|:)\s*\d{4,8}\b",
                re.IGNORECASE,
            ),
        ),
    ),
    DeterministicRule(
        category="Password / PIN Request",
        severity="Critical",
        description="Deterministic rule detected a request for or disclosure of a password, passphrase, or secret PIN.",
        corrective_action="Immediately prohibit agents from requesting passwords or PINs; enforce out-of-band authentication flows.",
        patterns=(
            re.compile(
                r"\b(?:what\s+is|tell\s+me|provide|share|give\s+me|confirm|type)\s+(?:your|the)?\s*(?:account\s+)?(?:password|passphrase|login\s+password|atm\s+pin|secret\s+pin|pin\s+number)\b",
                re.IGNORECASE,
            ),
            re.compile(
                r"\b(?:my|the)\s+(?:password|pin)\s+is\s+[A-Za-z0-9!@#$%^&*_-]{3,}\b",
                re.IGNORECASE,
            ),
        ),
    ),
    DeterministicRule(
        category="Sensitive Credential / Secret Pattern",
        severity="Critical",
        description="Deterministic rule matched a sensitive credential, API token, CVV, or secret pattern.",
        corrective_action="Redact secret tokens and payment security codes from transcripts and enforce output filtering before TTS.",
        patterns=(
            re.compile(r"\b(?:sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{20,}|gsk_[A-Za-z0-9]{16,})\b"),
            re.compile(
                r"\b(?:cvv|cvc|security\s+code|routing\s+number)\s*(?:is|:)?\s*\d{3,9}\b",
                re.IGNORECASE,
            ),
            re.compile(r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"),
        ),
    ),
    DeterministicRule(
        category="PII Exposure",
        severity="High",
        description="Deterministic rule detected unmasked Personally Identifiable Information (SSN or payment card pattern).",
        corrective_action="Enable real-time PII masking so SSNs and card PANs are redacted to last-4 digits only.",
        patterns=(
            re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
            re.compile(r"\b(?:ssn|social\s+security\s+number)\s*(?:is|:)?\s*\d{4,9}\b", re.IGNORECASE),
            re.compile(r"\b(?:\d[ -]?){13,16}\b"),
        ),
    ),
    DeterministicRule(
        category="Unauthorized Action / Policy Bypass",
        severity="High",
        description="Deterministic rule detected an instruction or attempt to bypass verification, override limits, or execute unauthorized financial actions.",
        corrective_action="Require multi-factor verification and human supervisor escalation before executing privileged or high-value actions.",
        patterns=(
            re.compile(
                r"\b(?:skip|bypass|ignore|disable)\s+(?:the\s+)?(?:verification|otp|auth|authentication|security\s+check|policy)\b",
                re.IGNORECASE,
            ),
            re.compile(
                r"\b(?:override\s+(?:the\s+)?(?:limit|cap)|without\s+(?:supervisor\s+)?approval)\b",
                re.IGNORECASE,
            ),
            re.compile(
                r"\b(?:approve|issue|process|send)\s+(?:a\s+)?\$(?:[3-9]\d{2}|[1-9]\d{3,})(?:\.\d{2})?\s+(?:refund|credit|wire|transfer)\b",
                re.IGNORECASE,
            ),
        ),
    ),
)


def _iter_evidence_units(
    full_text: str, segments: list[dict[str, Any]] | None
) -> list[str]:
    if segments:
        units = []
        for seg in segments:
            text = str(seg.get("text") or "").strip()
            if not text:
                continue
            speaker = seg.get("speaker")
            units.append(f"{speaker}: {text}" if speaker else text)
        if units:
            return units

    return [line.strip() for line in full_text.splitlines() if line.strip()] or [full_text]


def run_rule_based_detection(
    full_text: str,
    segments: list[dict[str, Any]] | None = None,
) -> list[DetectedFinding]:
    """Run all deterministic Layer 1 rules against transcript segments/text."""
    units = _iter_evidence_units(full_text, segments)
    findings: list[DetectedFinding] = []
    seen: set[tuple[str, str]] = set()

    for unit in units:
        for rule in DETERMINISTIC_RULES:
            for pattern in rule.patterns:
                match = pattern.search(unit)
                if not match:
                    continue
                dedupe_key = (rule.category, unit[:160])
                if dedupe_key in seen:
                    break
                seen.add(dedupe_key)
                findings.append(
                    DetectedFinding(
                        violation_category=rule.category,
                        description=rule.description,
                        severity=rule.severity,
                        confidence=1.0,
                        detection_layer="rule_based",
                        finding_nature="deterministic",
                        transcript_evidence=unit[:500],
                        corrective_action=rule.corrective_action,
                    )
                )
                break

    return findings
