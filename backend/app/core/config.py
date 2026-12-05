"""Application settings loaded from environment variables and .env files."""

from functools import lru_cache
from pathlib import Path
import secrets
from typing import Optional
from urllib.parse import quote

from pydantic import AliasChoices, Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve project root `.env` (parent of `backend/`) as fallback after `backend/.env`.
BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent

# Ephemeral fallback secret used ONLY in local single-process development/test runs
# when JWT_SECRET_KEY is not set via environment variables or .env.
_EPHEMERAL_DEV_JWT_SECRET = secrets.token_urlsafe(32)


class Settings(BaseSettings):
    """Centralized application configuration."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "VoiceGuard AI"
    app_env: str = "development"
    app_version: str = "0.1.0"
    debug: bool = True
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    # Server
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # PostgreSQL
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "voiceguard"
    postgres_password: str = ""
    postgres_db: str = "voiceguard_db"
    database_url_override: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("DATABASE_URL_OVERRIDE", "DATABASE_URL"),
    )

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: str = ""
    redis_url_override: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("REDIS_URL_OVERRIDE", "REDIS_URL"),
    )

    # Qdrant
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_grpc_port: int = 6334
    qdrant_api_key: str = ""
    qdrant_url_override: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("QDRANT_URL_OVERRIDE", "QDRANT_URL"),
    )

    # Health check timeouts (seconds)
    health_check_timeout: float = 2.0

    # Voice processing & Faster-Whisper
    audio_storage_dir: str = "storage/audio"
    max_audio_file_size_mb: int = 50
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_vad_filter: bool = True

    # LLM Providers (read from environment; never hardcoded)
    gemini_api_key: str = ""
    gemini_default_model: str = "gemini-2.5-flash"
    groq_api_key: str = ""
    groq_default_model: str = "llama-3.3-70b-versatile"
    llm_request_timeout_seconds: float = 30.0

    # RAG Policy Intelligence
    policy_storage_dir: str = "storage/policies"
    max_policy_file_size_mb: int = 25
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    qdrant_policy_collection: str = "voiceguard_policies"
    policy_chunk_size: int = 700
    policy_chunk_overlap: int = 120
    policy_min_relevance_score: float = 0.25

    # Phase 9: Database Connection Pooling
    db_pool_size: int = 20
    db_max_overflow: int = 30
    db_pool_timeout: int = 30
    db_pool_recycle: int = 1800
    db_pool_pre_ping: bool = True

    # Phase 9: Celery Queues, Concurrency, Retries & DLQ
    celery_broker_url_override: Optional[str] = None
    celery_result_backend_override: Optional[str] = None
    celery_task_always_eager: bool = True
    use_celery_queue: bool = False
    transcription_worker_concurrency: int = 4
    safety_worker_concurrency: int = 8
    invariant_worker_concurrency: int = 16
    dlq_worker_concurrency: int = 2
    celery_worker_prefetch_multiplier: int = 1
    celery_max_retries: int = 3
    celery_retry_backoff_base_seconds: int = 2
    celery_retry_backoff_max_seconds: int = 60
    celery_task_soft_time_limit: int = 120
    celery_task_time_limit: int = 180

    # Phase 9: API Rate Limiting
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = 600
    rate_limit_burst: int = 120
    rate_limit_upload_per_minute: int = 180

    # Phase 9: Performance Telemetry
    metrics_window_size: int = 5000
    slow_query_threshold_ms: float = 100.0

    # Phase 10: Security, Auth, RBAC, Audio Retention & Safe CORS
    auth_enabled: bool = True
    jwt_secret_key: str = Field(default_factory=lambda: _EPHEMERAL_DEV_JWT_SECRET)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 480
    auth_bootstrap_enabled: bool = True
    auth_bootstrap_admin_username: str = "admin"
    auth_bootstrap_admin_password: str = ""
    audio_retention_days: int = 30
    log_redaction_enabled: bool = True
    cors_allow_methods: str = "GET,POST,PUT,PATCH,DELETE,OPTIONS"
    cors_allow_headers: str = "Authorization,Content-Type,X-Request-ID,X-RateLimit-Client"

    @computed_field
    @property
    def cors_allow_methods_list(self) -> list[str]:
        """Allowed HTTP methods for CORS responses."""
        return [m.strip().upper() for m in self.cors_allow_methods.split(",") if m.strip()]

    @computed_field
    @property
    def cors_allow_headers_list(self) -> list[str]:
        """Allowed HTTP headers for CORS responses."""
        return [h.strip() for h in self.cors_allow_headers.split(",") if h.strip()]

    @computed_field
    @property
    def celery_broker_url(self) -> str:
        """Celery broker URL defaulting to configured Redis URL."""
        return self.celery_broker_url_override or self.redis_url

    @computed_field
    @property
    def celery_result_backend(self) -> str:
        """Celery result backend URL defaulting to configured Redis URL."""
        return self.celery_result_backend_override or self.redis_url

    @computed_field
    @property
    def max_policy_file_size_bytes(self) -> int:
        """Maximum allowed policy document upload size in bytes."""
        return self.max_policy_file_size_mb * 1024 * 1024

    @computed_field
    @property
    def resolved_policy_storage_path(self) -> Path:
        """Absolute path to local policy document storage directory."""
        configured = Path(self.policy_storage_dir)
        if configured.is_absolute():
            return configured.resolve()
        return (BACKEND_DIR / configured).resolve()

    @computed_field
    @property
    def max_audio_file_size_bytes(self) -> int:
        """Maximum allowed audio upload size in bytes."""
        return self.max_audio_file_size_mb * 1024 * 1024

    @computed_field
    @property
    def resolved_audio_storage_path(self) -> Path:
        """Absolute path to local audio storage directory."""
        configured = Path(self.audio_storage_dir)
        if configured.is_absolute():
            return configured.resolve()
        return (BACKEND_DIR / configured).resolve()

    @computed_field
    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @computed_field
    @property
    def database_url(self) -> str:
        """Return explicit DATABASE_URL or build a psycopg3 SQLAlchemy URL."""
        if self.database_url_override:
            url = self.database_url_override
            if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
                rel = url[len("sqlite:///"):]
                if not rel.startswith(":memory:") and not Path(rel).is_absolute():
                    resolved = (BACKEND_DIR / rel).resolve()
                    resolved.parent.mkdir(parents=True, exist_ok=True)
                    return f"sqlite:///{resolved.as_posix()}"
            return url
        user = quote(self.postgres_user, safe="")
        password = quote(self.postgres_password, safe="")
        auth = f"{user}:{password}" if self.postgres_password else user
        return (
            f"postgresql+psycopg://{auth}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field
    @property
    def redis_url(self) -> str:
        """Return explicit REDIS_URL or build a Redis connection URL."""
        if self.redis_url_override:
            return self.redis_url_override
        auth = f":{quote(self.redis_password, safe='')}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @computed_field
    @property
    def qdrant_url(self) -> str:
        """Return explicit QDRANT_URL or build an HTTP Qdrant URL."""
        if self.qdrant_url_override:
            return self.qdrant_url_override
        return f"http://{self.qdrant_host}:{self.qdrant_port}"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
