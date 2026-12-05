"""ORM models for Phase 10 Authentication, RBAC, and Security Audit Logs."""

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, Index, JSON, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin

JSONVariant = JSON().with_variant(JSONB(), "postgresql")

VALID_ROLES = ("admin", "operator", "reviewer", "viewer")


class UserAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores authenticated VoiceGuard AI operator, reviewer, viewer, and admin accounts."""

    __tablename__ = "users"

    username: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    email: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(24), nullable=False, default="viewer", index=True
    )  # admin | operator | reviewer | viewer
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, index=True
    )
    last_login_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class SecurityAuditLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable audit log recording authentication, access denials, and mutating actions."""

    __tablename__ = "security_audit_logs"
    __table_args__ = (
        Index("ix_sec_audit_actor_created", "actor_username", "created_at"),
        Index("ix_sec_audit_action_outcome", "action", "outcome", "created_at"),
    )

    actor_username: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )
    actor_role: Mapped[str] = mapped_column(String(24), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    outcome: Mapped[str] = mapped_column(
        String(24), nullable=False, index=True
    )  # success | denied | failed
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    request_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
