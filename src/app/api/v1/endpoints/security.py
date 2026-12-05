"""Security audit logs, redacted env status, redaction preview, and retention purge APIs."""

from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.redaction import redact_sensitive_text
from app.core.security import AuthenticatedPrincipal, require_roles
from app.db.session import get_db
from app.schemas.security import (
    RedactionPreviewRequest,
    RedactionPreviewResponse,
    RetentionPurgeRequest,
    RetentionPurgeResponse,
    SecurityAuditLogResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/security", tags=["Security & Compliance"])


@router.get(
    "/audit-logs",
    response_model=list[SecurityAuditLogResponse],
    summary="Query security audit events (admin/reviewer)",
)
def list_audit_logs(
    actor_username: Optional[str] = Query(default=None),
    outcome: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _principal: AuthenticatedPrincipal = Depends(require_roles("admin", "reviewer")),
) -> list[SecurityAuditLogResponse]:
    """Return immutable security audit trail entries."""
    rows = auth_service.list_security_audit_logs(
        db,
        actor_username=actor_username,
        outcome=outcome,
        limit=limit,
    )
    return [SecurityAuditLogResponse.model_validate(r) for r in rows]


@router.get(
    "/env-status",
    summary="Inspect environment security posture with secret values masked (admin only)",
)
def get_env_security_status(
    settings: Settings = Depends(get_settings),
    _principal: AuthenticatedPrincipal = Depends(require_roles("admin")),
) -> dict[str, Any]:
    """Report configuration status while masking every credential and API key."""
    return auth_service.get_masked_environment_status(settings)


@router.post(
    "/retention/purge",
    response_model=RetentionPurgeResponse,
    summary="Purge expired audio files and redact expired transcripts per retention policy (admin only)",
)
def purge_expired_audio(
    request: Request,
    payload: RetentionPurgeRequest = Body(default_factory=RetentionPurgeRequest),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    principal: AuthenticatedPrincipal = Depends(require_roles("admin")),
) -> RetentionPurgeResponse:
    """Execute or dry-run retention policy deletion of expired call audio."""
    return auth_service.purge_expired_calls_and_audio(
        db,
        payload,
        settings,
        actor_username=principal.username,
        actor_role=principal.role,
        ip_address=request.client.host if request.client else None,
    )


@router.post(
    "/redact-preview",
    response_model=RedactionPreviewResponse,
    summary="Test deterministic PII and secret redaction filter",
)
def preview_redaction(
    payload: RedactionPreviewRequest,
    _principal: AuthenticatedPrincipal = Depends(
        require_roles("admin", "operator", "reviewer")
    ),
) -> RedactionPreviewResponse:
    """Apply sensitive data redaction rules to supplied text."""
    redacted = redact_sensitive_text(payload.text)
    return RedactionPreviewResponse(
        redacted_text=redacted,
        changed=(redacted != payload.text),
    )
