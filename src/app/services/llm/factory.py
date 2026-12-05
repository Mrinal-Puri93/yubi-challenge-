"""Factory and catalog for pluggable LLM providers."""

from app.core.config import Settings
from app.core.exceptions import ProviderConfigurationException
from app.schemas.agent import ProviderCatalogItem
from app.services.llm.base import BaseLLMProvider
from app.services.llm.gemini_provider import GeminiProvider
from app.services.llm.groq_provider import GroqProvider

SUPPORTED_MODELS: dict[str, list[str]] = {
    "gemini": [
        "gemini-3.8-flash",
        "gemini-2.5-pro",
        "gemini-2.0-flash",
    ],
    "groq": [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "mixtral-8x7b-32768",
    ],
}

DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-3.8-flash",
    "groq": "llama-3.3-70b-versatile",
}


def get_default_model(provider: str, settings: Settings) -> str:
    """Return configured default model for a provider."""
    normalized = provider.lower().strip()
    if normalized == "gemini":
        return settings.gemini_default_model or DEFAULT_MODELS["gemini"]
    if normalized == "groq":
        return settings.groq_default_model or DEFAULT_MODELS["groq"]
    raise ProviderConfigurationException(
        f"Unsupported LLM provider '{provider}'.",
        details={"supported_providers": ["gemini", "groq"]},
    )


def get_llm_provider(provider: str, settings: Settings) -> BaseLLMProvider:
    """Instantiate a configured LLM provider from environment settings."""
    normalized = provider.lower().strip()
    if normalized == "gemini":
        if not settings.gemini_api_key.strip():
            raise ProviderConfigurationException(
                "GEMINI_API_KEY is not configured in environment variables.",
                details={"provider": "gemini", "env_var": "GEMINI_API_KEY"},
            )
        return GeminiProvider(
            api_key=settings.gemini_api_key.strip(),
            timeout_seconds=settings.llm_request_timeout_seconds,
        )

    if normalized == "groq":
        if not settings.groq_api_key.strip():
            raise ProviderConfigurationException(
                "GROQ_API_KEY is not configured in environment variables.",
                details={"provider": "groq", "env_var": "GROQ_API_KEY"},
            )
        return GroqProvider(
            api_key=settings.groq_api_key.strip(),
            timeout_seconds=settings.llm_request_timeout_seconds,
        )

    raise ProviderConfigurationException(
        f"Unsupported LLM provider '{provider}'.",
        details={"supported_providers": ["gemini", "groq"]},
    )


def get_provider_catalog(settings: Settings) -> list[ProviderCatalogItem]:
    """Return provider metadata and configuration status without exposing secrets."""
    return [
        ProviderCatalogItem(
            provider="gemini",
            display_name="Google Gemini",
            configured=bool(settings.gemini_api_key.strip()),
            default_model=get_default_model("gemini", settings),
            models=SUPPORTED_MODELS["gemini"],
        ),
        ProviderCatalogItem(
            provider="groq",
            display_name="Groq",
            configured=bool(settings.groq_api_key.strip()),
            default_model=get_default_model("groq", settings),
            models=SUPPORTED_MODELS["groq"],
        ),
    ]
