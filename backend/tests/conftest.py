from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
import app.models.mentor  # noqa: F401
import app.models.memory  # noqa: F401
import app.models.tasks  # noqa: F401
import app.models.workspace  # noqa: F401
from app.services.memory_service import seed_initial_memory
from app.services.task_service import seed_curriculum


@pytest.fixture()
def test_db_session(tmp_path: Path) -> Generator[Session, None, None]:
    """Provide an isolated SQLite session for each test."""
    db_file = tmp_path / "test_forge.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    seed_initial_memory(session)
    seed_curriculum(session)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def test_settings() -> Settings:
    """Provide deterministic test settings without reading local .env."""
    return Settings(
        _env_file=None,
        gemini_api_key="",
        gemini_model="gemini-test-model",
        gemini_timeout_seconds=10,
        database_url="sqlite:///:memory:",
        mentor_recent_history_limit=4,
    )


@pytest.fixture()
def client(test_db_session: Session, test_settings: Settings) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated test DB and test settings."""
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield test_db_session

    def override_get_settings() -> Settings:
        return test_settings

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings

    with TestClient(app) as test_client:
        yield test_client
