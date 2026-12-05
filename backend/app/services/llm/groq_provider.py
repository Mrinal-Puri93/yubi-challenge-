"""Groq API provider implementation."""

import time

import httpx

from app.core.exceptions import ProviderUpstreamException
from app.services.llm.base import (
    BaseLLMProvider,
    LLMRequest,
    LLMResponse,
    raise_for_provider_http_error,
)

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqProvider(BaseLLMProvider):
    """Calls Groq OpenAI-compatible Chat Completions API using GROQ_API_KEY."""

    provider_name = "groq"

    def __init__(self, api_key: str, timeout_seconds: float = 30.0) -> None:
        self._api_key = api_key
        self._timeout = timeout_seconds

    def generate(self, request: LLMRequest) -> LLMResponse:
        messages = [{"role": "system", "content": request.system_prompt}]
        for msg in request.messages:
            messages.append({"role": msg.role, "content": msg.content})

        payload = {
            "model": request.model,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }

        start = time.perf_counter()
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(
                    GROQ_CHAT_COMPLETIONS_URL,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {self._api_key}",
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise ProviderUpstreamException(
                "Groq API request timed out.",
                details={"provider": "groq", "model": request.model},
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUpstreamException(
                f"Failed to connect to Groq API: {type(exc).__name__}",
                details={"provider": "groq"},
            ) from exc

        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        raise_for_provider_http_error("Groq", response)

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise ProviderUpstreamException(
                "Groq returned no completion choices.",
                details={"provider": "groq", "model": request.model},
            )

        first = choices[0]
        text = ((first.get("message") or {}).get("content") or "").strip()
        if not text:
            raise ProviderUpstreamException(
                "Groq returned an empty response.",
                details={"provider": "groq", "finish_reason": first.get("finish_reason")},
            )

        usage = data.get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens") or 0)
        completion_tokens = int(usage.get("completion_tokens") or 0)
        total_tokens = int(usage.get("total_tokens") or (prompt_tokens + completion_tokens))

        return LLMResponse(
            content=text,
            provider=self.provider_name,
            model=request.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            finish_reason=first.get("finish_reason"),
        )
