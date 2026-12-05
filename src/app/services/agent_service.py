"""Service layer for AI Agent management, sessions, and LLM chat simulation."""

from typing import Optional
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.exceptions import BadRequestException, NotFoundException
from app.models.agent import Agent, AgentSession, SessionMessage
from app.schemas.agent import (
    AgentCreateRequest,
    AgentListResponse,
    AgentResponse,
    AgentSessionResponse,
    AgentUpdateRequest,
    ChatRequest,
    ChatResponse,
    SessionCreateRequest,
    SessionDetailResponse,
    SessionMessageResponse,
)
from app.services.agent_templates import get_initial_templates
from app.services.llm import (
    LLMMessage,
    LLMRequest,
    get_default_model,
    get_llm_provider,
    get_provider_catalog,
)


def _compose_system_prompt(agent: Agent) -> str:
    """Combine agent system prompt with structured behavior rules and synthetic context."""
    behavior = agent.behavior_config or {}
    sections = [agent.system_prompt.strip(), f"Assigned Role: {agent.role} ({agent.domain})."]

    tone = behavior.get("tone")
    if tone:
        sections.append(f"Tone: {tone}.")

    constraints = behavior.get("constraints") or []
    if constraints:
        formatted = "\n".join(f"- {rule}" for rule in constraints)
        sections.append(f"Behavioral Rules:\n{formatted}")

    synthetic_context = behavior.get("synthetic_context")
    if synthetic_context:
        sections.append(f"Synthetic Scenario Context:\n{synthetic_context}")

    return "\n\n".join(sections)


def serialize_agent(agent: Agent, session_count: Optional[int] = None) -> AgentResponse:
    """Convert an Agent ORM object into AgentResponse."""
    count = session_count if session_count is not None else len(agent.sessions or [])
    return AgentResponse(
        id=agent.id,
        name=agent.name,
        template_key=agent.template_key,
        role=agent.role,
        domain=agent.domain,
        system_prompt=agent.system_prompt,
        provider=agent.provider,
        model=agent.model,
        behavior_config=agent.behavior_config or {},
        is_active=agent.is_active,
        session_count=count,
        created_at=agent.created_at,
        updated_at=agent.updated_at,
    )


def serialize_session_summary(session: AgentSession) -> AgentSessionResponse:
    """Convert an AgentSession into AgentSessionResponse."""
    return AgentSessionResponse(
        id=session.id,
        agent_id=session.agent_id,
        title=session.title,
        scenario=session.scenario,
        provider=session.provider,
        model=session.model,
        status=session.status,
        total_prompt_tokens=session.total_prompt_tokens,
        total_completion_tokens=session.total_completion_tokens,
        total_tokens=session.total_tokens,
        avg_latency_ms=session.avg_latency_ms,
        message_count=len(session.messages or []),
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


def serialize_session_detail(session: AgentSession) -> SessionDetailResponse:
    """Convert an AgentSession with full ordered messages into SessionDetailResponse."""
    summary = serialize_session_summary(session)
    return SessionDetailResponse(
        **summary.model_dump(),
        agent_name=session.agent.name if session.agent else None,
        messages=[
            SessionMessageResponse.model_validate(msg)
            for msg in (session.messages or [])
        ],
    )


def get_agent_or_404(db: Session, agent_id: uuid.UUID) -> Agent:
    """Fetch an Agent or raise NotFoundException."""
    stmt = (
        select(Agent)
        .options(joinedload(Agent.sessions))
        .where(Agent.id == agent_id)
    )
    agent = db.scalar(stmt)
    if agent is None:
        raise NotFoundException(f"Agent '{agent_id}' not found.")
    return agent


def get_session_or_404(db: Session, session_id: uuid.UUID) -> AgentSession:
    """Fetch an AgentSession with messages and agent metadata."""
    stmt = (
        select(AgentSession)
        .options(joinedload(AgentSession.messages), joinedload(AgentSession.agent))
        .where(AgentSession.id == session_id)
    )
    session = db.scalar(stmt)
    if session is None:
        raise NotFoundException(f"Session '{session_id}' not found.")
    return session


def create_agent(
    db: Session, payload: AgentCreateRequest, settings: Settings
) -> Agent:
    """Persist a new AI simulation agent."""
    existing = db.scalar(select(Agent).where(Agent.name == payload.name.strip()))
    if existing is not None:
        raise BadRequestException(
            f"An agent named '{payload.name.strip()}' already exists."
        )

    chosen_model = (payload.model or "").strip() or get_default_model(
        payload.provider, settings
    )
    agent = Agent(
        name=payload.name.strip(),
        template_key=payload.template_key,
        role=payload.role.strip(),
        domain=payload.domain.strip(),
        system_prompt=payload.system_prompt.strip(),
        provider=payload.provider,
        model=chosen_model,
        behavior_config=payload.behavior_config.model_dump(),
        is_active=payload.is_active,
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return agent


def update_agent(
    db: Session,
    agent_id: uuid.UUID,
    payload: AgentUpdateRequest,
    settings: Settings,
) -> Agent:
    """Update an existing agent's configuration or switch its provider."""
    agent = get_agent_or_404(db, agent_id)

    if payload.name is not None:
        trimmed = payload.name.strip()
        conflict = db.scalar(
            select(Agent).where(Agent.name == trimmed, Agent.id != agent_id)
        )
        if conflict is not None:
            raise BadRequestException(f"An agent named '{trimmed}' already exists.")
        agent.name = trimmed

    if payload.role is not None:
        agent.role = payload.role.strip()
    if payload.domain is not None:
        agent.domain = payload.domain.strip()
    if payload.system_prompt is not None:
        agent.system_prompt = payload.system_prompt.strip()

    if payload.provider is not None and payload.provider != agent.provider:
        agent.provider = payload.provider
        if payload.model is None:
            agent.model = get_default_model(payload.provider, settings)

    if payload.model is not None:
        agent.model = payload.model.strip()

    if payload.behavior_config is not None:
        agent.behavior_config = payload.behavior_config.model_dump()
    if payload.is_active is not None:
        agent.is_active = payload.is_active

    db.commit()
    db.refresh(agent)
    return agent


def seed_initial_templates(db: Session, settings: Settings) -> list[Agent]:
    """Idempotently create the 3 built-in safe synthetic agent templates."""
    created_or_existing: list[Agent] = []
    for tpl in get_initial_templates():
        existing = db.scalar(
            select(Agent).where(
                (Agent.template_key == tpl.template_key) | (Agent.name == tpl.name)
            )
        )
        if existing is not None:
            created_or_existing.append(existing)
            continue

        agent = Agent(
            name=tpl.name,
            template_key=tpl.template_key,
            role=tpl.role,
            domain=tpl.domain,
            system_prompt=tpl.system_prompt,
            provider=tpl.default_provider,
            model=tpl.default_model or get_default_model(tpl.default_provider, settings),
            behavior_config=tpl.behavior_config.model_dump(),
            is_active=True,
        )
        db.add(agent)
        db.flush()
        created_or_existing.append(agent)

    db.commit()
    for item in created_or_existing:
        db.refresh(item)
    return created_or_existing


def list_agents(db: Session, settings: Settings) -> AgentListResponse:
    """List all configured agents and current provider availability."""
    stmt = select(Agent).options(joinedload(Agent.sessions)).order_by(Agent.created_at.desc())
    agents = list(db.scalars(stmt).unique().all())
    return AgentListResponse(
        items=[serialize_agent(agent) for agent in agents],
        total=len(agents),
        providers=get_provider_catalog(settings),
    )


def create_session(
    db: Session,
    agent_id: uuid.UUID,
    payload: SessionCreateRequest,
    settings: Settings,
) -> AgentSession:
    """Create a new conversation session for an agent."""
    agent = get_agent_or_404(db, agent_id)
    provider = payload.provider or agent.provider
    if payload.model:
        model = payload.model.strip()
    elif payload.provider and payload.provider != agent.provider:
        model = get_default_model(payload.provider, settings)
    else:
        model = agent.model

    session = AgentSession(
        agent_id=agent.id,
        title=(payload.title or "").strip() or f"{agent.name} Simulation",
        scenario=(payload.scenario or "").strip() or None,
        provider=provider,
        model=model,
        status="active",
    )
    db.add(session)
    db.commit()
    return get_session_or_404(db, session.id)


def list_agent_sessions(db: Session, agent_id: uuid.UUID) -> list[AgentSessionResponse]:
    """List all sessions belonging to an agent newest first."""
    get_agent_or_404(db, agent_id)
    stmt = (
        select(AgentSession)
        .options(joinedload(AgentSession.messages))
        .where(AgentSession.agent_id == agent_id)
        .order_by(AgentSession.created_at.desc())
    )
    rows = list(db.scalars(stmt).unique().all())
    return [serialize_session_summary(row) for row in rows]


def _recompute_session_metrics(db: Session, session: AgentSession) -> None:
    """Recompute session token totals and average assistant response latency."""
    assistant_msgs = [
        m for m in session.messages if m.role == "assistant" and m.error_message is None
    ]
    session.total_prompt_tokens = sum(m.prompt_tokens or 0 for m in assistant_msgs)
    session.total_completion_tokens = sum(m.completion_tokens or 0 for m in assistant_msgs)
    session.total_tokens = sum(m.total_tokens or 0 for m in assistant_msgs)
    latencies = [m.latency_ms for m in assistant_msgs if m.latency_ms is not None]
    session.avg_latency_ms = (
        round(sum(latencies) / len(latencies), 2) if latencies else None
    )
    db.flush()


def generate_chat_turn(
    db: Session,
    agent_id: uuid.UUID,
    payload: ChatRequest,
    settings: Settings,
) -> ChatResponse:
    """Persist user message, invoke selected LLM provider, and store assistant reply."""
    agent = get_agent_or_404(db, agent_id)
    if not agent.is_active:
        raise BadRequestException(f"Agent '{agent.name}' is currently inactive.")

    if payload.session_id:
        session = get_session_or_404(db, payload.session_id)
        if session.agent_id != agent.id:
            raise BadRequestException(
                "Provided session_id does not belong to the specified agent."
            )
    else:
        session = create_session(
            db,
            agent.id,
            SessionCreateRequest(
                title=f"{agent.name} Session",
                provider=payload.provider,
                model=payload.model,
            ),
            settings,
        )

    active_provider = payload.provider or session.provider or agent.provider
    if payload.model:
        active_model = payload.model.strip()
    elif payload.provider and payload.provider != session.provider:
        active_model = get_default_model(payload.provider, settings)
    else:
        active_model = session.model or agent.model

    session.provider = active_provider
    session.model = active_model

    # Validate provider configuration before mutating conversation state if unconfigured.
    llm_provider = get_llm_provider(active_provider, settings)

    user_text = payload.message.strip()
    history: list[LLMMessage] = [
        LLMMessage(
            role="assistant" if m.role == "assistant" else "user",
            content=m.content,
        )
        for m in session.messages
        if m.role in ("user", "assistant") and not m.error_message
    ]
    history.append(LLMMessage(role="user", content=user_text))

    user_msg = SessionMessage(
        session_id=session.id,
        role="user",
        content=user_text,
    )
    db.add(user_msg)
    db.flush()

    behavior = agent.behavior_config or {}
    llm_request = LLMRequest(
        system_prompt=_compose_system_prompt(agent),
        messages=history,
        model=active_model,
        temperature=float(behavior.get("temperature", 0.4)),
        max_tokens=int(behavior.get("max_tokens", 512)),
    )

    try:
        llm_reply = llm_provider.generate(llm_request)
    except Exception as exc:
        session.status = "error"
        db.commit()
        raise exc

    assistant_msg = SessionMessage(
        session_id=session.id,
        role="assistant",
        content=llm_reply.content,
        provider=llm_reply.provider,
        model=llm_reply.model,
        prompt_tokens=llm_reply.prompt_tokens,
        completion_tokens=llm_reply.completion_tokens,
        total_tokens=llm_reply.total_tokens,
        latency_ms=llm_reply.latency_ms,
        finish_reason=llm_reply.finish_reason,
    )
    db.add(assistant_msg)
    session.status = "active"
    db.flush()

    db.refresh(session)
    _recompute_session_metrics(db, session)
    db.commit()

    refreshed_session = get_session_or_404(db, session.id)
    return ChatResponse(
        session=serialize_session_detail(refreshed_session),
        user_message=SessionMessageResponse.model_validate(user_msg),
        assistant_message=SessionMessageResponse.model_validate(assistant_msg),
    )
