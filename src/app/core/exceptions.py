"""Custom exception hierarchy and FastAPI global exception handlers."""

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger, request_id_ctx

logger = get_logger(__name__)


class AppException(Exception):
    """Base application exception carrying HTTP status and structured error info."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "APP_ERROR",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class BadRequestException(AppException):
    """Raised when a client request fails semantic validation."""

    def __init__(self, message: str = "Invalid request", details: Optional[Any] = None) -> None:
        super().__init__(
            message,
            code="BAD_REQUEST",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class NotFoundException(AppException):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str = "Resource not found", details: Optional[Any] = None) -> None:
        super().__init__(
            message,
            code="NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details=details,
        )


class DatabaseException(AppException):
    """Raised on database connectivity or persistence errors."""

    def __init__(
        self, message: str = "Database operation failed", details: Optional[Any] = None
    ) -> None:
        super().__init__(
            message,
            code="DATABASE_ERROR",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class ServiceUnavailableException(AppException):
    """Raised when an external dependency (DB, Redis, Qdrant) is unavailable."""

    def __init__(
        self, message: str = "Required service unavailable", details: Optional[Any] = None
    ) -> None:
        super().__init__(
            message,
            code="SERVICE_UNAVAILABLE",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class TranscriptionException(AppException):
    """Raised when Faster-Whisper audio transcription fails."""

    def __init__(
        self, message: str = "Audio transcription failed", details: Optional[Any] = None
    ) -> None:
        super().__init__(
            message,
            code="TRANSCRIPTION_FAILED",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details,
        )


class ProviderConfigurationException(AppException):
    """Raised when an LLM provider is unconfigured (e.g., missing API key) or unsupported."""

    def __init__(
        self, message: str = "LLM provider is not configured", details: Optional[Any] = None
    ) -> None:
        super().__init__(
            message,
            code="PROVIDER_NOT_CONFIGURED",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class ProviderRateLimitException(AppException):
    """Raised when an upstream LLM provider returns a rate limit (HTTP 429)."""

    def __init__(
        self, message: str = "LLM provider rate limit exceeded", details: Optional[Any] = None
    ) -> None:
        super().__init__(
            message,
            code="PROVIDER_RATE_LIMITED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details=details,
        )


class ProviderUpstreamException(AppException):
    """Raised when an upstream LLM provider returns an error or times out."""

    def __init__(
        self, message: str = "Upstream LLM provider error", details: Optional[Any] = None
    ) -> None:
        super().__init__(
            message,
            code="PROVIDER_ERROR",
            status_code=status.HTTP_502_BAD_GATEWAY,
            details=details,
        )


def _error_payload(
    *,
    code: str,
    message: str,
    details: Optional[Any] = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": request_id_ctx.get("-"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global exception handlers to the FastAPI application."""

    @app.exception_handler(AppException)
    async def handle_app_exception(_request: Request, exc: AppException) -> JSONResponse:
        logger.warning("Application exception [%s]: %s", exc.code, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(code=exc.code, message=exc.message, details=exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning("Request validation error: %s", exc.errors())
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_payload(
                code="VALIDATION_ERROR",
                message="Request validation failed",
                details=exc.errors(),
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        logger.warning("HTTP exception [%s]: %s", exc.status_code, exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                code=f"HTTP_{exc.status_code}",
                message=str(exc.detail),
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected internal error occurred",
            ),
        )
