"""Authentication, RBAC user management, retention purge, and env protection services."""

from datetime import datetime, timedelta, timezone
from typing import Any, Optional
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppException, BadRequestException, NotFoundException
from app.core.security import (
    create_access_token,
    hash_password,
    record_security_audit,
    verify_password,
)
from app.models.call import Call
from app.models.security import SecurityAuditLog, UserAccount
from app.schemas.security import (
    LoginRequest,
    RetentionPurgeRequest,
    RetentionPurgeResponse,
    TokenResponse,
    UserCreateRequest,
    UserResponse,
    UserRoleUpdateRequest,
)
from app.services.storage_service import delete_stored_audio


def bootstrap_initial_admin(
    db: Session, settings: Settings, *, ip_address: Optional[str] = None
) -> UserAccount:
    """Idempotently bootstrap the initial admin user when enabled and users table is empty."""
    if not settings.auth_bootstrap_enabled:
        raise AppException(
            "Initial admin bootstrap is disabled in this environment.",
            code="BOOTSTRAP_DISABLED",
            status_code=403,
        )

    if not settings.auth_bootstrap_admin_password or len(settings.auth_bootstrap_admin_password.strip()) < 8:
        raise BadRequestException(
            "AUTH_BOOTSTRAP_ADMIN_PASSWORD must be configured (>= 8 characters) before bootstrapping."
        )

    existing = db.scalar(
        select(UserAccount).where(
            UserAccount.username == settings.auth_bootstrap_admin_username
        )
    )
    if existing is not None:
        return existing

    user_count = int(db.scalar(select(func.count(UserAccount.id))) or 0)
    if user_count > 0:
        raise AppException(
            "Bootstrap rejected because user accounts already exist.",
            code="BOOTSTRAP_NOT_EMPTY",
            status_code=409,
        )

    admin = UserAccount(
        username=settings.auth_bootstrap_admin_username,
        email=f"{settings.auth_bootstrap_admin_username}@voiceguard.local",
        full_name="VoiceGuard Platform Administrator",
        password_hash=hash_password(settings.auth_bootstrap_admin_password),
        role="admin",
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)

    record_security_audit(
        db,
        actor_username=admin.username,
        actor_role="admin",
        action="bootstrap_admin",
        resource_type="user",
        resource_id=str(admin.id),
        outcome="success",
        ip_address=ip_address,
    )
    return admin


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    settings: Settings,
    *,
    ip_address: Optional[str] = None,
) -> TokenResponse:
    """Authenticate username/password and issue a signed JWT Bearer token."""
    username = payload.username.strip()
    user = db.scalar(select(UserAccount).where(UserAccount.username == username))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        record_security_audit(
            db,
            actor_username=username or "unknown",
            actor_role="anonymous",
            action="login",
            resource_type="auth",
            outcome="failed",
            ip_address=ip_address,
            details={"reason": "invalid_credentials_or_inactive"},
        )
        raise AppException(
            "Invalid username or password.",
            code="INVALID_CREDENTIALS",
            status_code=401,
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    token, ttl = create_access_token(
        username=user.username,
        role=user.role,
        user_id=str(user.id),
        settings=settings,
    )
    record_security_audit(
        db,
        actor_username=user.username,
        actor_role=user.role,
        action="login",
        resource_type="auth",
        resource_id=str(user.id),
        outcome="success",
        ip_address=ip_address,
    )
    return TokenResponse(
        access_token=token,
        expires_in_seconds=ttl,
        user=UserResponse.model_validate(user),
    )


def create_user(
    db: Session,
    payload: UserCreateRequest,
    *,
    actor_username: str,
    actor_role: str,
    ip_address: Optional[str] = None,
) -> UserAccount:
    """Create a new RBAC user account."""
    username = payload.username.strip()
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise BadRequestException("Invalid email address format.")

    existing = db.scalar(
        select(UserAccount).where(
            (UserAccount.username == username) | (UserAccount.email == email)
        )
    )
    if existing is not None:
        raise BadRequestException(f"Username '{username}' or email already exists.")

    user = UserAccount(
        username=username,
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_security_audit(
        db,
        actor_username=actor_username,
        actor_role=actor_role,
        action="create_user",
        resource_type="user",
        resource_id=str(user.id),
        outcome="success",
        ip_address=ip_address,
        details={"created_username": user.username, "role": user.role},
    )
    return user


def list_users(db: Session) -> list[UserResponse]:
    """List registered user accounts safely (never exposing password hashes)."""
    rows = list(db.scalars(select(UserAccount).order_by(UserAccount.created_at.asc())))
    return [UserResponse.model_validate(r) for r in rows]


def update_user_role(
    db: Session,
    user_id: uuid.UUID,
    payload: UserRoleUpdateRequest,
    *,
    actor_username: str,
    actor_role: str,
    ip_address: Optional[str] = None,
) -> UserAccount:
    """Update a user's RBAC role or active flag."""
    user = db.get(UserAccount, user_id)
    if user is None:
        raise NotFoundException(f"User '{user_id}' not found.")
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)

    record_security_audit(
        db,
        actor_username=actor_username,
        actor_role=actor_role,
        action="update_user_role",
        resource_type="user",
        resource_id=str(user.id),
        outcome="success",
        ip_address=ip_address,
        details={"role": user.role, "is_active": user.is_active},
    )
    return user


def list_security_audit_logs(
    db: Session,
    *,
    actor_username: Optional[str] = None,
    outcome: Optional[str] = None,
    limit: int = 50,
) -> list[SecurityAuditLog]:
    """Query recent security audit events."""
    stmt = select(SecurityAuditLog)
    if actor_username:
        stmt = stmt.where(SecurityAuditLog.actor_username == actor_username)
    if outcome:
        stmt = stmt.where(SecurityAuditLog.outcome == outcome)
    return list(
        db.scalars(stmt.order_by(SecurityAuditLog.created_at.desc()).limit(limit))
    )


def get_masked_environment_status(settings: Settings) -> dict[str, Any]:
    """Return environment configuration readiness with all secret keys safely masked."""
    def _mask_state(secret_value: str) -> dict[str, Any]:
        configured = bool(secret_value and secret_value.strip())
        return {
            "configured": configured,
            "masked_preview": "***CONFIGURED***" if configured else "NOT_SET",
        }

    return {
        "app_env": settings.app_env,
        "auth_enabled": settings.auth_enabled,
        "cors_origins": settings.cors_origins_list,
        "cors_allow_methods": settings.cors_allow_methods_list,
        "audio_retention_days": settings.audio_retention_days,
        "log_redaction_enabled": settings.log_redaction_enabled,
        "secrets": {
            "jwt_secret_key": _mask_state(settings.jwt_secret_key),
            "postgres_password": _mask_state(settings.postgres_password),
            "redis_password": _mask_state(settings.redis_password),
            "gemini_api_key": _mask_state(settings.gemini_api_key),
            "groq_api_key": _mask_state(settings.groq_api_key),
            "qdrant_api_key": _mask_state(settings.qdrant_api_key),
        },
    }


def purge_expired_calls_and_audio(
    db: Session,
    payload: RetentionPurgeRequest,
    settings: Settings,
    *,
    actor_username: str,
    actor_role: str,
    ip_address: Optional[str] = None,
) -> RetentionPurgeResponse:
    """Purge audio binaries on disk and mark expired calls redacted/purged."""
    now = datetime.now(timezone.utc)
    if payload.older_than_days is not None:
        cutoff = now - timedelta(days=payload.older_than_days)
        stmt = select(Call).where(
            Call.purged_at.is_(None),
            Call.created_at <= cutoff,
        )
    else:
        stmt = select(Call).where(
            Call.purged_at.is_(None),
            Call.retention_expires_at.is_not(None),
            Call.retention_expires_at <= now,
        )

    expired_calls = list(db.scalars(stmt))
    purged_ids: list[uuid.UUID] = []
    deleted_files = 0

    for call in expired_calls:
        purged_ids.append(call.id)
        if payload.dry_run:
            continue
        if call.storage_path and delete_stored_audio(call.storage_path, settings):
            deleted_files += 1
        call.storage_path = None
        call.stored_filename = None
        call.purged_at = now
        if call.transcript is not None:
            call.transcript.full_text = "[PURGED_BY_RETENTION_POLICY]"
            call.transcript.segments = []

    if not payload.dry_run and expired_calls:
        db.commit()

    record_security_audit(
        db,
        actor_username=actor_username,
        actor_role=actor_role,
        action="retention_purge",
        resource_type="audio_retention",
        outcome="success",
        ip_address=ip_address,
        details={
            "dry_run": payload.dry_run,
            "evaluated_expired_calls": len(expired_calls),
            "deleted_audio_files": deleted_files,
        },
    )

    return RetentionPurgeResponse(
        dry_run=payload.dry_run,
        evaluated_expired_calls=len(expired_calls),
        purged_calls=0 if payload.dry_run else len(purged_ids),
        deleted_audio_files=deleted_files,
        purged_call_ids=purged_ids,
    )
