"""AI Agent management, templates, session creation, and chat simulation endpoints."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import require_roles
from app.db.session import get_db
from app.schemas.agent import (
    AgentCreateRequest,
    AgentListResponse,
    AgentResponse,
    AgentSessionResponse,
    AgentTemplateResponse,
    AgentUpdateRequest,
    ChatRequest,
    ChatResponse,
    SessionCreateRequest,
    SessionDetailResponse,
)
from app.services import agent_service
from app.services.agent_templates import get_initial_templates

router = APIRouter(prefix="/agents", tags=["Agents & LLM Simulation"])


@router.get(
    "/templates",
    response_model=list[AgentTemplateResponse],
    summary="List initial safe synthetic agent templates",
)
def list_agent_templates() -> list[AgentTemplateResponse]:
    """Return built-in Customer Support, Banking, and Healthcare simulation templates."""
    return get_initial_templates()


@router.post(
    "/seed-templates",
    response_model=list[AgentResponse],
    summary="Idempotently seed initial agent templates into PostgreSQL",
)
def seed_agent_templates(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin")),
) -> list[AgentResponse]:
    """Create any missing built-in simulation agent templates in the database."""
    agents = agent_service.seed_initial_templates(db, settings)
    return [agent_service.serialize_agent(agent) for agent in agents]


@router.post(
    "",
    response_model=AgentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new AI simulation agent",
)
def create_agent(
    payload: AgentCreateRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin", "operator")),
) -> AgentResponse:
    """Create and persist a configured LLM simulation agent."""
    agent = agent_service.create_agent(db, payload, settings)
    return agent_service.serialize_agent(agent, session_count=0)


@router.get(
    "",
    response_model=AgentListResponse,
    summary="List configured AI agents and LLM provider status",
)
def list_agents(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AgentListResponse:
    """List all persisted AI agents and environment-configured LLM providers."""
    return agent_service.list_agents(db, settings)


@router.get(
    "/{agent_id}",
    response_model=AgentResponse,
    summary="Get a single AI agent configuration",
)
def get_agent(
    agent_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> AgentResponse:
    """Retrieve agent metadata, system prompt, and behavior configuration."""
    agent = agent_service.get_agent_or_404(db, agent_id)
    return agent_service.serialize_agent(agent)


@router.patch(
    "/{agent_id}",
    response_model=AgentResponse,
    summary="Update agent system prompt, behavior, or LLM provider",
)
def update_agent(
    agent_id: uuid.UUID,
    payload: AgentUpdateRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin", "operator")),
) -> AgentResponse:
    """Update agent configuration or switch between Gemini and Groq providers."""
    agent = agent_service.update_agent(db, agent_id, payload, settings)
    return agent_service.serialize_agent(agent)


@router.post(
    "/{agent_id}/sessions",
    response_model=SessionDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new simulation conversation session",
)
def start_agent_session(
    agent_id: uuid.UUID,
    payload: SessionCreateRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin", "operator")),
) -> SessionDetailResponse:
    """Create a new persisted simulation session for the specified agent."""
    session = agent_service.create_session(db, agent_id, payload, settings)
    return agent_service.serialize_session_detail(session)


@router.get(
    "/{agent_id}/sessions",
    response_model=list[AgentSessionResponse],
    summary="List simulation sessions for an agent",
)
def list_agent_sessions(
    agent_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[AgentSessionResponse]:
    """Return all conversation sessions associated with an agent."""
    return agent_service.list_agent_sessions(db, agent_id)


@router.post(
    "/{agent_id}/chat",
    response_model=ChatResponse,
    summary="Send a chat message to an agent and generate an LLM response",
)
def chat_with_agent(
    agent_id: uuid.UUID,
    payload: ChatRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin", "operator")),
) -> ChatResponse:
    """Generate an LLM reply via Gemini or Groq and persist full history + token/latency metrics."""
    return agent_service.generate_chat_turn(db, agent_id, payload, settings)
