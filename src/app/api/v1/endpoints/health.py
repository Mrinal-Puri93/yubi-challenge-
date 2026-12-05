"""Health and readiness endpoints."""

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.exceptions import ServiceUnavailableException
from app.schemas.health import HealthResponse
from app.services.health_service import evaluate_system_health

router = APIRouter(prefix="/health", tags=["Health"])


@router.get(
    "",
    response_model=HealthResponse,
    summary="System health check",
    description="Check API liveness and connectivity to PostgreSQL, Redis, and Qdrant.",
)
async def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service health status and per-dependency connectivity diagnostics."""
    return await evaluate_system_health(settings)


@router.get(
    "/ready",
    response_model=HealthResponse,
    summary="Strict readiness check",
    description="Returns 200 only when all backing dependencies are reachable; otherwise 503.",
)
async def get_readiness(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Strict readiness probe for orchestrators and load balancers."""
    health = await evaluate_system_health(settings)
    if health.status != "healthy":
        down_services = [
            name
            for name, info in health.services.model_dump().items()
            if info["status"] != "up"
        ]
        raise ServiceUnavailableException(
            message="One or more backing services are unavailable",
            details={"unavailable_services": down_services},
        )
    return health
