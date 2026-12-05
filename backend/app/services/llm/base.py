"""Base abstractions and shared error translation for LLM providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal, Optional

import httpx

from app.core.exceptions import (
    ProviderConfigurationException,
    ProviderRateLimitException,
    ProviderUpstreamException,
)


@dataclass(frozen=True)
class LLMMessage:
    """Normalized conversational message."""

    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class LLMRequest:
    """Normalized generation request passed to any LLM provider."""

    system_prompt: str
    messages: list[LLMMessage]
    model: str
    temperature: float = 0.4
    max_tokens: int = 512


@dataclass(frozen=True)
class LLMResponse:
    """Normalized generation response with token usage and latency."""

    content: str
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float
    finish_reason: Optional[str] = None


def raise_for_provider_http_error(provider_name: str, response: httpx.Response) -> None:
    """Map upstream HTTP errors and rate limits into structured AppExceptions."""
    if response.is_success:
        return

    detail_message = f"{provider_name} returned HTTP {response.status_code}"
    try:
        body = response.json()
        err_obj = body.get("error") if isinstance(body, dict) else None
        if isinstance(err_obj, dict) and err_obj.get("message"):
            detail_message = f"{provider_name}: {err_obj['message']}"
    except Exception:
        pass

    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After")
        raise ProviderRateLimitException(
            f"{detail_message}. Please wait before retrying or switch providers.",
            details={
                "provider": provider_name,
                "status_code": 429,
                "retry_after": retry_after,
            },
        )

    if response.status_code in (401, 403):
        raise ProviderConfigurationException(
            f"{provider_name} authentication failed. Verify the configured API key.",
            details={"provider": provider_name, "status_code": response.status_code},
        )

    raise ProviderUpstreamException(
        detail_message,
        details={"provider": provider_name, "status_code": response.status_code},
    )


class BaseLLMProvider(ABC):
    """Abstract base class for pluggable LLM providers."""

    provider_name: str

    @abstractmethod
    def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate a single assistant response from conversation history."""
