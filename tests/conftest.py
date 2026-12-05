"""Shared pytest fixtures for VoiceGuard AI backend tests."""

from collections.abc import Generator
from pathlib import Path
import secrets

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Provide isolated Settings pointing storage to a temp directory."""
    storage_dir = tmp_path / "audio_storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    policy_dir = tmp_path / "policy_storage"
    policy_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        database_url_override=f"sqlite:///{tmp_path / 'test.db'}",
        audio_storage_dir=str(storage_dir),
        max_audio_file_size_mb=1,
        policy_storage_dir=str(policy_dir),
        max_policy_file_size_mb=1,
        whisper_model_size="tiny",
        jwt_secret_key=secrets.token_urlsafe(32),
        auth_bootstrap_admin_password=secrets.token_urlsafe(16),
    )


@pytest.fixture
def db_session(test_settings: Settings) -> Generator[Session, None, None]:
    """Create a fresh test database schema per test."""
    engine = create_engine(
        test_settings.database_url,
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def anon_client(
    test_settings: Settings, db_session: Session
) -> Generator[TestClient, None, None]:
    """Provide an unauthenticated FastAPI TestClient for verifying auth enforcement."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def override_get_settings() -> Settings:
        return test_settings

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def client(
    test_settings: Settings, db_session: Session
) -> Generator[TestClient, None, None]:
    """Provide an authenticated admin FastAPI TestClient wired to isolated test DB."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def override_get_settings() -> Settings:
        return test_settings

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings

    token, _ = create_access_token(
        username="test-admin",
        role="admin",
        user_id="00000000-0000-0000-0000-000000000001",
        settings=test_settings,
    )

    try:
        with TestClient(
            app, headers={"Authorization": f"Bearer {token}"}
        ) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
