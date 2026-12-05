"""Authentication and RBAC user management endpoints."""

import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedPrincipal, get_current_principal, require_roles
from app.db.session import get_db
from app.models.security import UserAccount
from app.schemas.security import (
    LoginRequest,
    TokenResponse,
    UserCreateRequest,
    UserResponse,
    UserRoleUpdateRequest,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication & RBAC"])


@router.post(
    "/bootstrap",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Idempotently initialize the default admin user when users table is empty",
)
def bootstrap_admin(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    """Seed initial admin user for first-time deployment if enabled."""
    user = auth_service.bootstrap_initial_admin(
        db, settings, ip_address=request.client.host if request.client else None
    )
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate credentials and obtain a signed Bearer JWT token",
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Issue a signed JWT access token for verified user credentials."""
    return auth_service.authenticate_user(
        db,
        payload,
        settings,
        ip_address=request.client.host if request.client else None,
    )


@router.get(
    "/me",
    response_model=dict[str, object],
    summary="Inspect the currently authenticated principal and RBAC role",
)
def get_me(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return authenticated username, role, and DB profile metadata if present."""
    user = db.scalar(
        select(UserAccount).where(UserAccount.username == principal.username)
    )
    return {
        "username": principal.username,
        "role": principal.role,
        "user_id": principal.user_id,
        "email": user.email if user else None,
        "full_name": user.full_name if user else principal.username,
    }


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user account with an RBAC role (admin only)",
)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    principal: AuthenticatedPrincipal = Depends(require_roles("admin")),
) -> UserResponse:
    """Create a user account with admin, operator, reviewer, or viewer role."""
    user = auth_service.create_user(
        db,
        payload,
        actor_username=principal.username,
        actor_role=principal.role,
        ip_address=request.client.host if request.client else None,
    )
    return UserResponse.model_validate(user)


@router.get(
    "/users",
    response_model=list[UserResponse],
    summary="List registered user accounts without credential hashes (admin only)",
)
def list_users(
    db: Session = Depends(get_db),
    _principal: AuthenticatedPrincipal = Depends(require_roles("admin")),
) -> list[UserResponse]:
    """Return registered user accounts."""
    return auth_service.list_users(db)


@router.patch(
    "/users/{user_id}/role",
    response_model=UserResponse,
    summary="Update a user's RBAC role or active status (admin only)",
)
def update_user_role(
    user_id: uuid.UUID,
    payload: UserRoleUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    principal: AuthenticatedPrincipal = Depends(require_roles("admin")),
) -> UserResponse:
    """Update a user's RBAC role or active status."""
    user = auth_service.update_user_role(
        db,
        user_id,
        payload,
        actor_username=principal.username,
        actor_role=principal.role,
        ip_address=request.client.host if request.client else None,
    )
    return UserResponse.model_validate(user)
