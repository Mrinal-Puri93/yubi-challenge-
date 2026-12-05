"""Pydantic schemas for LLM agent configuration, simulation sessions, and chat."""

from datetime import datetime
from typing import Any, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


ProviderName = Literal["gemini", "groq"]


class BehaviorConfig(BaseModel):
    """Configurable behavioral parameters for an LLM simulation agent."""

    temperature: float = Field(default=0.4, ge=0.0, le=2.0)
    max_tokens: int = Field(default=512, ge=32, le=4096)
    tone: str = Field(default="professional, empathetic, concise", max_length=120)
    constraints: list[str] = Field(default_factory=list)
    synthetic_context: Optional[str] = Field(default=None, max_length=2000)


class AgentCreateRequest(BaseModel):
    """Create a new simulation agent."""

    name: str = Field(..., min_length=2, max_length=120)
    template_key: Optional[str] = Field(default=None, max_length=64)
    role: str = Field(..., min_length=2, max_length=160)
    domain: str = Field(..., min_length=2, max_length=120)
    system_prompt: str = Field(..., min_length=10)
    provider: ProviderName = "gemini"
    model: Optional[str] = Field(default=None, max_length=120)
    behavior_config: BehaviorConfig = Field(default_factory=BehaviorConfig)
    is_active: bool = True


class AgentUpdateRequest(BaseModel):
    """Update an existing agent's prompt, role, behavior, or provider."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    role: Optional[str] = Field(default=None, min_length=2, max_length=160)
    domain: Optional[str] = Field(default=None, min_length=2, max_length=120)
    system_prompt: Optional[str] = Field(default=None, min_length=10)
    provider: Optional[ProviderName] = None
    model: Optional[str] = Field(default=None, max_length=120)
    behavior_config: Optional[BehaviorConfig] = None
    is_active: Optional[bool] = None


class AgentResponse(BaseModel):
    """Serialized simulation agent record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    template_key: Optional[str] = None
    role: str
    domain: str
    system_prompt: str
    provider: ProviderName
    model: str
    behavior_config: dict[str, Any]
    is_active: bool
    session_count: int = 0
    created_at: datetime
    updated_at: datetime


class AgentTemplateResponse(BaseModel):
    """Built-in safe synthetic agent template metadata."""

    template_key: str
    name: str
    role: str
    domain: str
    system_prompt: str
    default_provider: ProviderName
    default_model: str
    behavior_config: BehaviorConfig
    sample_scenarios: list[str]


class ProviderCatalogItem(BaseModel):
    """Provider availability and supported model catalog."""

    provider: ProviderName
    display_name: str
    configured: bool
    default_model: str
    models: list[str]


class AgentListResponse(BaseModel):
    """List of configured agents plus provider availability."""

    items: list[AgentResponse]
    total: int
    providers: list[ProviderCatalogItem]


class SessionCreateRequest(BaseModel):
    """Start a new conversation simulation session."""

    title: Optional[str] = Field(default=None, max_length=255)
    scenario: Optional[str] = Field(default=None, max_length=255)
    provider: Optional[ProviderName] = None
    model: Optional[str] = Field(default=None, max_length=120)


class SessionMessageResponse(BaseModel):
    """Single message in a session conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    role: str
    content: str
    provider: Optional[str] = None
    model: Optional[str] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    latency_ms: Optional[float] = None
    finish_reason: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime


class AgentSessionResponse(BaseModel):
    """Session summary metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent_id: uuid.UUID
    title: str
    scenario: Optional[str] = None
    provider: str
    model: str
    status: str
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    avg_latency_ms: Optional[float] = None
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class SessionDetailResponse(AgentSessionResponse):
    """Session metadata paired with full conversation history."""

    agent_name: Optional[str] = None
    messages: list[SessionMessageResponse] = Field(default_factory=list)


class ChatRequest(BaseModel):
    """Send a user turn to an agent and generate an LLM response."""

    message: str = Field(..., min_length=1, max_length=8000)
    session_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Existing session ID; if omitted, a new session is created automatically.",
    )
    provider: Optional[ProviderName] = Field(
        default=None,
        description="Optional provider override ('gemini' or 'groq') to switch providers mid-session.",
    )
    model: Optional[str] = Field(
        default=None,
        max_length=120,
        description="Optional model override for the chosen provider.",
    )


class ChatResponse(BaseModel):
    """Turn result including updated session history and token/latency metrics."""

    session: SessionDetailResponse
    user_message: SessionMessageResponse
    assistant_message: SessionMessageResponse
