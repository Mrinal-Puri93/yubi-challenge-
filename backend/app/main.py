"""VoiceGuard AI FastAPI application entrypoint."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import time
import uuid

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger, request_id_ctx
from app.core.metrics import metrics_store
from app.core.rate_limiter import rate_limiter
from app.db.session import engine

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)

_RATE_LIMIT_EXEMPT_PATHS = {
    "/",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/api/v1/health",
    "/api/v1/health/ready",
    "/api/v1/performance/metrics",
    "/api/v1/performance/metrics/prometheus",
}


def _resolve_client_key(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    custom_client = request.headers.get("X-RateLimit-Client")
    if custom_client:
        return custom_client.strip()
    if request.client and request.client.host:
        return request.client.host
    return "local"


def _resolve_route_template(request: Request) -> str:
    route = request.scope.get("route")
    path_template = getattr(route, "path", None)
    if isinstance(path_template, str) and path_template:
        return path_template
    return request.url.path


def _validate_production_config() -> None:
    """Fail closed if production environment uses insecure defaults or wildcard CORS."""
    if settings.app_env.lower() == "production":
        if "change-in-production" in settings.jwt_secret_key or len(settings.jwt_secret_key) < 32:
            raise RuntimeError(
                "Insecure JWT_SECRET_KEY in production. Provide a unique secret >= 32 chars."
            )
        if "*" in settings.cors_origins_list:
            raise RuntimeError(
                "Wildcard CORS_ORIGINS='*' is forbidden in production when credentials are enabled."
            )


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application startup and graceful shutdown."""
    _validate_production_config()
    logger.info(
        "Starting %s v%s (%s)",
        settings.app_name,
        settings.app_version,
        settings.app_env,
    )
    yield
    logger.info("Shutting down %s", settings.app_name)
    engine.dispose()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    safe_origins = [o for o in settings.cors_origins_list if o != "*"]
    allow_credentials = bool(safe_origins) and ("*" not in settings.cors_origins_list)
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="VoiceGuard AI backend API.",
        docs_url="/docs" if settings.app_env.lower() != "production" else None,
        redoc_url="/redoc" if settings.app_env.lower() != "production" else None,
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=safe_origins or ["http://localhost:5173"],
        allow_credentials=allow_credentials,
        allow_methods=settings.cors_allow_methods_list,
        allow_headers=settings.cors_allow_headers_list,
    )

    @application.middleware("http")
    async def request_context_middleware(request: Request, call_next) -> Response:
        settings_override = application.dependency_overrides.get(get_settings)
        active_settings = settings_override() if settings_override else get_settings()
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()
        rl_headers: dict[str, str] = {}

        try:
            path = request.url.path
            if (
                active_settings.rate_limit_enabled
                and request.method != "OPTIONS"
                and path not in _RATE_LIMIT_EXEMPT_PATHS
            ):
                scope = "upload" if path.endswith("/upload") else "api"
                decision = rate_limiter.check(
                    _resolve_client_key(request), scope, active_settings
                )
                rl_headers = {
                    "X-RateLimit-Limit": str(decision.limit),
                    "X-RateLimit-Remaining": str(decision.remaining),
                    "X-RateLimit-Backend": decision.backend,
                }
                if not decision.allowed:
                    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                    metrics_store.record_http_request(
                        request.method, path, 429, elapsed_ms
                    )
                    rl_headers["Retry-After"] = str(decision.retry_after_seconds)
                    rl_headers["X-Request-ID"] = req_id
                    return JSONResponse(
                        status_code=429,
                        headers=rl_headers,
                        content={
                            "error": {
                                "code": "RATE_LIMIT_EXCEEDED",
                                "message": "API rate limit exceeded. Retry after backoff.",
                                "details": {
                                    "scope": scope,
                                    "retry_after_seconds": decision.retry_after_seconds,
                                },
                                "request_id": req_id,
                            }
                        },
                    )

            response = await call_next(request)
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            route_key = _resolve_route_template(request)
            metrics_store.record_http_request(
                request.method, route_key, response.status_code, elapsed_ms
            )

            response.headers["X-Request-ID"] = req_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Permissions-Policy"] = "camera=(), geolocation=(), microphone=()"
            if path.startswith(f"{active_settings.api_v1_prefix}/auth") or path.startswith(
                f"{active_settings.api_v1_prefix}/security"
            ):
                response.headers["Cache-Control"] = "no-store"
            for key, val in rl_headers.items():
                response.headers[key] = val

            if active_settings.debug or response.status_code >= 400 or elapsed_ms >= 200:
                logger.info(
                    "%s %s -> %s (%.2f ms)",
                    request.method,
                    request.url.path,
                    response.status_code,
                    elapsed_ms,
                )
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(application)
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    @application.get("/", tags=["Root"], summary="API metadata")
    async def root() -> dict[str, str]:
        """Basic root metadata endpoint."""
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "environment": settings.app_env,
            "health": f"{settings.api_v1_prefix}/health",
            "docs": "/docs",
        }

    return application


app = create_app()
