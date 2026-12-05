"""Google Gemini API provider implementation."""

import time

import httpx

from app.core.exceptions import ProviderUpstreamException
from app.services.llm.base import (
    BaseLLMProvider,
    LLMRequest,
    LLMResponse,
    raise_for_provider_http_error,
)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiProvider(BaseLLMProvider):
    """Calls Google Gemini generateContent REST API using GEMINI_API_KEY."""

    provider_name = "gemini"

    def __init__(self, api_key: str, timeout_seconds: float = 30.0) -> None:
        self._api_key = api_key
        self._timeout = timeout_seconds

    def generate(self, request: LLMRequest) -> LLMResponse:
        url = f"{GEMINI_API_BASE}/{request.model}:generateContent"
        contents = [
            {
                "role": "model" if msg.role == "assistant" else "user",
                "parts": [{"text": msg.content}],
            }
            for msg in request.messages
        ]

        payload = {
            "system_instruction": {"parts": [{"text": request.system_prompt}]},
            "contents": contents,
            "generationConfig": {
                "temperature": request.temperature,
                "maxOutputTokens": request.max_tokens,
            },
        }

        start = time.perf_counter()
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(
                    url,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": self._api_key,
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise ProviderUpstreamException(
                "Google Gemini request timed out.",
                details={"provider": "gemini", "model": request.model},
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUpstreamException(
                f"Failed to connect to Google Gemini API: {type(exc).__name__}",
                details={"provider": "gemini"},
            ) from exc

        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        raise_for_provider_http_error("Google Gemini", response)

        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise ProviderUpstreamException(
                "Google Gemini returned no response candidates.",
                details={"provider": "gemini", "model": request.model},
            )

        first = candidates[0]
        parts = (first.get("content") or {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts if isinstance(part, dict)).strip()
        if not text:
            raise ProviderUpstreamException(
                "Google Gemini returned an empty response.",
                details={"provider": "gemini", "finish_reason": first.get("finishReason")},
            )

        usage = data.get("usageMetadata") or {}
        prompt_tokens = int(usage.get("promptTokenCount") or 0)
        completion_tokens = int(usage.get("candidatesTokenCount") or 0)
        total_tokens = int(usage.get("totalTokenCount") or (prompt_tokens + completion_tokens))

        return LLMResponse(
            content=text,
            provider=self.provider_name,
            model=request.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            finish_reason=first.get("finishReason"),
        )
