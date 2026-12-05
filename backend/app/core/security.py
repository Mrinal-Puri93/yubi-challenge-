"""Password hashing, JWT signing/verification, and FastAPI RBAC dependencies."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Callable, Optional

from fastapi import Depends, Request, WebSocket, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.logging import request_id_ctx
from app.core.redaction import redact_mapping
from app.db.session import get_db
from app.models.security import SecurityAuditLog, VALID_ROLES

_PBKDF2_ITERATIONS = 310_000
_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Verified identity extracted from a signed JWT Bearer token."""

    username: str
    role: str
    user_id: Optional[str] = None


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a 16-byte random salt."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("ascii"),
        _PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password in constant time against a stored PBKDF2 hash."""
    try:
        scheme, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        actual_hex = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("ascii"),
            iterations,
        ).hex()
        return hmac.compare_digest(actual_hex, expected_hex)
    except Exception:
        return False


def create_access_token(
    *,
    username: str,
    role: str,
    user_id: Optional[str] = None,
    settings: Optional[Settings] = None,
    expires_delta: Optional[timedelta] = None,
) -> tuple[str, int]:
    """Create a signed HS256 JWT access token and return (token, ttl_seconds)."""
    cfg = settings or get_settings()
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=cfg.jwt_access_token_expire_minutes)
    exp = now + delta
    payload = {
        "sub": username,
        "role": role,
        "uid": user_id,
        "iss": "voiceguard-ai",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, cfg.jwt_secret_key, algorithm=cfg.jwt_algorithm)
    return token, max(1, int(delta.total_seconds()))


def decode_access_token(token: str, settings: Settings) -> AuthenticatedPrincipal:
    """Decode and validate an HS256 JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer="voiceguard-ai",
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppException(
            "Authentication token has expired.",
            code="TOKEN_EXPIRED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc
    except jwt.PyJWTError as exc:
        raise AppException(
            "Invalid authentication token.",
            code="INVALID_TOKEN",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    username = str(payload.get("sub") or "").strip()
    role = str(payload.get("role") or "").strip().lower()
    if not username or role not in VALID_ROLES:
        raise AppException(
            "Token claims are invalid or malformed.",
            code="INVALID_TOKEN",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    uid = payload.get("uid")
    return AuthenticatedPrincipal(
        username=username,
        role=role,
        user_id=str(uid) if uid else None,
    )


def record_security_audit(
    db: Session,
    *,
    actor_username: str,
    actor_role: str,
    action: str,
    resource_type: str,
    outcome: str = "success",
    resource_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    details: Optional[dict] = None,
) -> SecurityAuditLog:
    """Persist an immutable SecurityAuditLog row with sensitive values automatically redacted."""
    entry = SecurityAuditLog(
        actor_username=actor_username,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        outcome=outcome,
        ip_address=ip_address,
        request_id=request_id_ctx.get("-"),
        details_json=redact_mapping(details or {}),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def get_current_principal(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedPrincipal:
    """Resolve and verify the authenticated caller from Bearer JWT."""
    if not settings.auth_enabled:
        return AuthenticatedPrincipal(username="local-dev", role="admin", user_id=None)

    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AppException(
            "Authentication required. Provide a Bearer JWT token.",
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    principal = decode_access_token(credentials.credentials, settings)
    request.state.principal = principal
    return principal


def require_roles(*allowed_roles: str) -> Callable[..., AuthenticatedPrincipal]:
    """Dependency enforcing role-based access control and auditing denials."""
    normalized = tuple(r.lower() for r in allowed_roles)

    def _dependency(
        request: Request,
        principal: AuthenticatedPrincipal = Depends(get_current_principal),
        db: Session = Depends(get_db),
    ) -> AuthenticatedPrincipal:
        if normalized and principal.role not in normalized:
            client_ip = request.client.host if request.client else None
            record_security_audit(
                db,
                actor_username=principal.username,
                actor_role=principal.role,
                action=f"{request.method} {request.url.path}",
                resource_type="rbac_guard",
                outcome="denied",
                ip_address=client_ip,
                details={"required_roles": list(normalized)},
            )
            raise AppException(
                f"Insufficient permissions. Required role: {', '.join(normalized)}.",
                code="FORBIDDEN",
                status_code=status.HTTP_403_FORBIDDEN,
                details={"required_roles": list(normalized), "current_role": principal.role},
            )
        return principal

    return _dependency


def verify_websocket_principal(
    websocket: WebSocket, settings: Settings
) -> Optional[AuthenticatedPrincipal]:
    """Authenticate a WebSocket handshake via Bearer header or ?token= query param."""
    if not settings.auth_enabled:
        return AuthenticatedPrincipal(username="local-dev", role="admin", user_id=None)

    token: Optional[str] = None
    auth_header = websocket.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    elif "token" in websocket.query_params:
        token = websocket.query_params.get("token", "").strip()

    if not token:
        return None
    try:
        return decode_access_token(token, settings)
    except AppException:
        return None
