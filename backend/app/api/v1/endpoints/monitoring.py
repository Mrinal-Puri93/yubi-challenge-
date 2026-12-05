"""Live Monitoring WebSocket, conversation stream, and alert review endpoints."""

from typing import Optional
import uuid

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Depends,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    get_current_principal,
    require_roles,
    verify_websocket_principal,
)
from app.db.session import get_db
from app.schemas.monitoring import (
    AlertAcknowledgeRequest,
    AlertReviewRequest,
    LiveConversationCreateRequest,
    LiveConversationDetailResponse,
    LiveConversationResponse,
    LiveMessageCreateRequest,
    LiveMessageResponse,
    MonitoringAlertDetailResponse,
    MonitoringAlertListResponse,
)
from app.services import monitoring_service
from app.services.monitoring.broadcaster import broadcaster

router = APIRouter(prefix="/monitoring", tags=["Live Monitoring & Alerts"])


@router.websocket("/ws")
async def monitoring_websocket(
    websocket: WebSocket,
    settings: Settings = Depends(get_settings),
) -> None:
    """Stream real-time simulated transcript and alert events over authenticated WebSocket."""
    principal = verify_websocket_principal(websocket, settings)
    if principal is None:
        await websocket.close(code=1008, reason="Authentication required")
        return
    await broadcaster.connect(websocket)
    try:
        await websocket.send_json({"event": "connected", "channel": "monitoring"})
        while True:
            text = await websocket.receive_text()
            if text.strip().lower() == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        broadcaster.disconnect(websocket)
    except Exception:
        broadcaster.disconnect(websocket)


@router.post(
    "/conversations",
    response_model=LiveConversationDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a simulated active conversation for monitoring",
)
def start_live_conversation(
    payload: LiveConversationCreateRequest,
    db: Session = Depends(get_db),
    _principal=Depends(require_roles("admin", "operator")),
) -> LiveConversationDetailResponse:
    """Create a simulated live conversation stream."""
    return monitoring_service.create_live_conversation(db, payload)


@router.get(
    "/conversations",
    response_model=list[LiveConversationResponse],
    summary="List simulated active and ended conversations",
)
def list_live_conversations(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
) -> list[LiveConversationResponse]:
    """List monitored simulated conversations."""
    return monitoring_service.list_live_conversations(
        db, status=status_filter, limit=limit
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=LiveConversationDetailResponse,
    summary="Get live transcript and alerts for a simulated conversation",
)
def get_live_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
) -> LiveConversationDetailResponse:
    """Return full simulated conversation messages and alerts."""
    conv = monitoring_service.get_conversation_or_404(db, conversation_id)
    return monitoring_service.serialize_conversation_detail(conv)


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=LiveMessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Stream an incoming simulated message and trigger safety/invariant checks",
)
def stream_live_message(
    conversation_id: uuid.UUID,
    payload: LiveMessageCreateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    _principal=Depends(require_roles("admin", "operator")),
) -> LiveMessageResponse:
    """Persist a streamed message and evaluate safety + invariants in background or inline."""
    conv, msg, session_factory = monitoring_service.append_live_message(
        db, conversation_id, payload
    )

    if payload.run_in_background:
        background_tasks.add_task(
            monitoring_service.run_background_message_evaluation,
            session_factory,
            conv.id,
            msg.id,
        )
    else:
        monitoring_service.run_background_message_evaluation(
            session_factory, conv.id, msg.id
        )

    db.refresh(msg)
    return LiveMessageResponse.model_validate(msg)


@router.post(
    "/conversations/{conversation_id}/end",
    response_model=LiveConversationDetailResponse,
    summary="End a simulated conversation and run end-of-call temporal checks",
)
def end_live_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    _principal=Depends(require_roles("admin", "operator")),
) -> LiveConversationDetailResponse:
    """Close simulated conversation and check multi-turn temporal/disclosure invariants."""
    return monitoring_service.end_live_conversation(db, conversation_id)


@router.get(
    "/alerts",
    response_model=MonitoringAlertListResponse,
    summary="List monitoring alerts with severity and status filtering",
)
def list_monitoring_alerts(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    severity: Optional[str] = Query(default=None),
    conversation_id: Optional[uuid.UUID] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
) -> MonitoringAlertListResponse:
    """List persisted alerts stored in PostgreSQL."""
    return monitoring_service.list_alerts(
        db,
        status=status_filter,
        severity=severity,
        conversation_id=conversation_id,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/alerts/{alert_id}",
    response_model=MonitoringAlertDetailResponse,
    summary="Get alert detail and complete audit trail",
)
def get_monitoring_alert_detail(
    alert_id: uuid.UUID,
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
) -> MonitoringAlertDetailResponse:
    """Return full alert metadata and chronological audit trail."""
    alert = monitoring_service.get_alert_or_404(db, alert_id)
    return monitoring_service.serialize_alert_detail(alert)


@router.post(
    "/alerts/{alert_id}/acknowledge",
    response_model=MonitoringAlertDetailResponse,
    summary="Acknowledge an open monitoring alert",
)
def acknowledge_monitoring_alert(
    alert_id: uuid.UUID,
    payload: AlertAcknowledgeRequest = Body(default_factory=AlertAcknowledgeRequest),
    db: Session = Depends(get_db),
    _principal=Depends(require_roles("admin", "operator", "reviewer")),
) -> MonitoringAlertDetailResponse:
    """Acknowledge alert and log audit entry."""
    return monitoring_service.acknowledge_alert(db, alert_id, payload)


@router.post(
    "/alerts/{alert_id}/review",
    response_model=MonitoringAlertDetailResponse,
    summary="Review, resolve, or dismiss an alert with audit trail notes",
)
def review_monitoring_alert(
    alert_id: uuid.UUID,
    payload: AlertReviewRequest,
    db: Session = Depends(get_db),
    _principal=Depends(require_roles("admin", "operator", "reviewer")),
) -> MonitoringAlertDetailResponse:
    """Update review/resolution state on an alert and append to audit trail."""
    return monitoring_service.review_alert(db, alert_id, payload)
