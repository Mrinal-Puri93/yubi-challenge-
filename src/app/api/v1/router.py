"""Root router aggregating all API v1 endpoint routers with default JWT auth guard."""

from fastapi import APIRouter, Depends

from app.api.v1.endpoints.agents import router as agents_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.calls import router as calls_router
from app.api.v1.endpoints.evaluation import router as evaluation_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.invariants import router as invariants_router
from app.api.v1.endpoints.monitoring import router as monitoring_router
from app.api.v1.endpoints.performance import router as performance_router
from app.api.v1.endpoints.policies import router as policies_router
from app.api.v1.endpoints.safety import router as safety_router
from app.api.v1.endpoints.security import router as security_router
from app.api.v1.endpoints.sessions import router as sessions_router
from app.core.security import get_current_principal

_auth_guard = [Depends(get_current_principal)]

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(security_router)
api_router.include_router(calls_router, dependencies=_auth_guard)
api_router.include_router(agents_router, dependencies=_auth_guard)
api_router.include_router(policies_router, dependencies=_auth_guard)
api_router.include_router(safety_router, dependencies=_auth_guard)
api_router.include_router(invariants_router, dependencies=_auth_guard)
api_router.include_router(evaluation_router, dependencies=_auth_guard)
api_router.include_router(monitoring_router)
api_router.include_router(performance_router, dependencies=_auth_guard)
api_router.include_router(sessions_router, dependencies=_auth_guard)
