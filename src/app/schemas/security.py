"""Pydantic schemas for Phase 10 authentication, RBAC users, audit logs, and retention."""

from datetime import datetime
from typing import Any, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

RoleName = Literal["admin", "operator", "reviewer", "viewer"]


class LoginRequest(BaseModel):
    """Credentials for issuing a signed JWT Bearer token."""

    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)


class UserCreateRequest(BaseModel):
    """Create a user account with explicit RBAC role."""

    username: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9._-]+$")
    email: str = Field(..., min_length=5, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    role: RoleName = "viewer"


class UserRoleUpdateRequest(BaseModel):
    """Update a user's RBAC role or active flag."""

    role: Optional[RoleName] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    """Public user projection excluding credential hashes."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    email: str
    full_name: str
    role: RoleName
    is_active: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT login response."""

    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserResponse


class SecurityAuditLogResponse(BaseModel):
    """Serialized security audit event."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_username: str
    actor_role: str
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    outcome: str
    ip_address: Optional[str] = None
    request_id: Optional[str] = None
    details_json: dict[str, Any]
    created_at: datetime


class RetentionPurgeRequest(BaseModel):
    """Run audio file retention cleanup (supports dry-run inspection)."""

    dry_run: bool = False
    older_than_days: Optional[int] = Field(default=None, ge=0, le=3650)


class RetentionPurgeResponse(BaseModel):
    """Summary of audio retention purge execution."""

    dry_run: bool
    evaluated_expired_calls: int
    purged_calls: int
    deleted_audio_files: int
    purged_call_ids: list[uuid.UUID]


class RedactionPreviewRequest(BaseModel):
    """Preview deterministic PII & credential redaction."""

    text: str = Field(..., min_length=1, max_length=10000)


class RedactionPreviewResponse(BaseModel):
    """Redacted output without exposing original secrets."""

    redacted_text: str
    changed: bool
