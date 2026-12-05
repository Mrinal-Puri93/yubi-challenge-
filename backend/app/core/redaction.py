"""Deterministic redaction utilities for PII, credentials, API keys, and audit logs."""

import re
from typing import Any

SENSITIVE_FIELD_NAMES = {
    "password",
    "password_hash",
    "secret",
    "jwt_secret_key",
    "api_key",
    "gemini_api_key",
    "groq_api_key",
    "qdrant_api_key",
    "redis_password",
    "postgres_password",
    "authorization",
    "token",
    "access_token",
    "refresh_token",
    "otp",
    "pin",
    "ssn",
}

_BEARER_PATTERN = re.compile(r"(Bearer\s+)[A-Za-z0-9\-_\.=]{12,}", re.IGNORECASE)
_API_KEY_PATTERN = re.compile(
    r"\b(?:AIza[0-9A-Za-z\-_]{16,}|gsk_[0-9A-Za-z]{16,}|sk-[0-9A-Za-z]{16,})\b"
)
_SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD_PATTERN = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
_OTP_PATTERN = re.compile(
    r"\b((?:otp|one[- ]time\s+passcode|pin|password|passcode)\s*(?:is|:|=)?\s*)([A-Za-z0-9!@#$%^&*._-]{4,64})",
    re.IGNORECASE,
)


def redact_sensitive_text(text: str) -> str:
    """Mask API keys, bearer tokens, SSNs, card numbers, and inline OTP/password tokens."""
    if not text:
        return text
    masked = _BEARER_PATTERN.sub(r"\1[REDACTED_TOKEN]", text)
    masked = _API_KEY_PATTERN.sub("[REDACTED_API_KEY]", masked)
    masked = _SSN_PATTERN.sub("***-**-****", masked)
    masked = _CARD_PATTERN.sub("[REDACTED_PAN]", masked)
    masked = _OTP_PATTERN.sub(r"\1[REDACTED]", masked)
    return masked


def redact_mapping(value: Any) -> Any:
    """Recursively redact sensitive keys and string secrets inside dicts/lists."""
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_lower = str(k).lower()
            if key_lower in SENSITIVE_FIELD_NAMES or any(
                marker in key_lower for marker in ("secret", "password", "api_key", "token")
            ):
                sanitized[k] = "[REDACTED]" if v else ""
            else:
                sanitized[k] = redact_mapping(v)
        return sanitized
    if isinstance(value, list):
        return [redact_mapping(item) for item in value]
    if isinstance(value, str):
        return redact_sensitive_text(value)
    return value
