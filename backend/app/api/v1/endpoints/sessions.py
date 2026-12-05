"""Simulation session history retrieval endpoints."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.agent import SessionDetailResponse
from app.services import agent_service

router = APIRouter(prefix="/sessions", tags=["Simulation Sessions"])


@router.get(
    "/{session_id}",
    response_model=SessionDetailResponse,
    summary="Get complete session conversation history and metrics",
)
def get_session_detail(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> SessionDetailResponse:
    """Return a simulation session with full message history, token usage, and latency."""
    session = agent_service.get_session_or_404(db, session_id)
    return agent_service.serialize_session_detail(session)
