"""Schemas for system health and readiness responses."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class ServiceHealth(BaseModel):
    """Health status for an individual backing service."""

    status: Literal["up", "down"] = Field(..., description="Connectivity status of the service.")
    latency_ms: float = Field(..., ge=0.0, description="Probe duration in milliseconds.")
    message: Optional[str] = Field(default=None, description="Diagnostic or confirmation message.")


class HealthServices(BaseModel):
    """Status breakdown across infrastructure dependencies."""

    postgres: ServiceHealth
    redis: ServiceHealth
    qdrant: ServiceHealth


class HealthResponse(BaseModel):
    """Top-level health payload returned by GET /api/v1/health."""

    status: Literal["healthy", "degraded"]
    service: str
    version: str
    environment: str
    timestamp: datetime
    services: HealthServices
