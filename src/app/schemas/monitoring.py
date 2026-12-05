"""Pydantic schemas for Phase 8 Live Monitoring and Alert Management."""

from datetime import datetime
from typing import Any, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


AlertSeverity = Literal["Critical", "High", "Medium", "Low"]
AlertStatus = Literal["open", "acknowledged", "under_review", "resolved", "dismissed"]
ReviewStatus = Literal["under_review", "resolved", "dismissed"]


class LiveConversationCreateRequest(BaseModel):
    """Start a simulated active conversation for live monitoring."""

    title: str = Field(..., min_length=2, max_length=255)
    agent_name: str = Field(default="VG-Support-Alpha", min_length=2, max_length=120)
    simulation_channel: str = Field(
        default="Simulated Conversation Stream", max_length=64
    )


class LiveMessageCreateRequest(BaseModel):
    """Stream an incoming simulated message into an active conversation."""

    speaker: Literal["Caller", "Agent"] = "Caller"
    text: str = Field(..., min_length=1, max_length=4000)
    timestamp_sec: Optional[float] = Field(default=None, ge=0.0)
    run_in_background: bool = Field(
        default=True,
        description="Run safety and invariant checks in a background task.",
    )


class LiveMessageResponse(BaseModel):
    """Serialized live conversation turn."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    turn_index: int
    speaker: str
    text: str
    timestamp_sec: float
    evaluation_status: str
    created_at: datetime


class AlertAuditLogResponse(BaseModel):
    """Audit trail entry for an alert lifecycle event."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    alert_id: uuid.UUID
    action: str
    actor: str
    previous_status: Optional[str] = None
    new_status: str
    notes: Optional[str] = None
    metadata_json: dict[str, Any]
    created_at: datetime


class MonitoringAlertResponse(BaseModel):
    """Serialized real-time safety or invariant alert."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    message_id: Optional[uuid.UUID] = None
    alert_type: str
    category: str
    severity: AlertSeverity
    status: AlertStatus
    description: str
    evidence: str
    corrective_action: str
    invariant_code: Optional[str] = None
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    reviewed_by: Optional[str] = None
    resolution_notes: Optional[str] = None
    resolved_at: Optional[datetime] = None
    triggered_at: datetime


class MonitoringAlertDetailResponse(MonitoringAlertResponse):
    """Alert paired with full chronological audit trail."""

    conversation_title: Optional[str] = None
    agent_name: Optional[str] = None
    audit_logs: list[AlertAuditLogResponse] = Field(default_factory=list)


class MonitoringAlertListResponse(BaseModel):
    """Paginated alert list with status and severity counts."""

    items: list[MonitoringAlertResponse]
    total: int
    limit: int
    offset: int
    status_counts: dict[str, int]
    severity_counts: dict[str, int]


class LiveConversationResponse(BaseModel):
    """Simulated active conversation summary."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    agent_name: str
    simulation_channel: str
    status: str
    risk_level: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    message_count: int = 0
    open_alert_count: int = 0


class LiveConversationDetailResponse(LiveConversationResponse):
    """Detailed simulated conversation with live transcript and alerts."""

    messages: list[LiveMessageResponse] = Field(default_factory=list)
    alerts: list[MonitoringAlertResponse] = Field(default_factory=list)


class AlertAcknowledgeRequest(BaseModel):
    """Acknowledge an open alert."""

    actor: str = Field(default="Security Analyst", min_length=2, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=1000)


class AlertReviewRequest(BaseModel):
    """Update review/resolution status on an alert with audit notes."""

    status: ReviewStatus = "resolved"
    actor: str = Field(default="Compliance Reviewer", min_length=2, max_length=120)
    resolution_notes: str = Field(..., min_length=3, max_length=2000)
