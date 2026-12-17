from __future__ import annotations

from collections.abc import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.base import Base


def _build_engine(database_url: str):
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(database_url, connect_args=connect_args, echo=False)


settings = get_settings()
engine = _build_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Create all database tables, run lightweight column checks, and seed defaults."""
    # Import models so SQLAlchemy registers metadata before create_all
    import app.models.mentor  # noqa: F401
    import app.models.memory  # noqa: F401
    import app.models.tasks  # noqa: F401
    import app.models.workspace  # noqa: F401
    import app.models.skills  # noqa: F401
    from app.services.memory_service import seed_initial_memory
    from app.services.task_service import seed_curriculum

    Base.metadata.create_all(bind=engine)

    # Backward-compatible migration for existing SQLite databases
    with engine.begin() as conn:
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(mentor_messages)")).fetchall()]
        if "session_id" not in cols:
            conn.execute(text("ALTER TABLE mentor_messages ADD COLUMN session_id INTEGER"))
        task_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(engineering_tasks)")).fetchall()]
        if "workflow_stage" not in task_cols:
            conn.execute(
                text(
                    "ALTER TABLE engineering_tasks ADD COLUMN workflow_stage VARCHAR(64) DEFAULT '1_ticket_assignment' NOT NULL"
                )
            )
        if "assignment_category" not in task_cols:
            conn.execute(
                text(
                    "ALTER TABLE engineering_tasks ADD COLUMN assignment_category VARCHAR(64) DEFAULT 'debugging' NOT NULL"
                )
            )
        if "starter_template_slug" not in task_cols:
            conn.execute(text("ALTER TABLE engineering_tasks ADD COLUMN starter_template_slug VARCHAR(64)"))
        if "workspace_id" not in task_cols:
            conn.execute(text("ALTER TABLE engineering_tasks ADD COLUMN workspace_id INTEGER"))
        if "workspace_path" not in task_cols:
            conn.execute(text("ALTER TABLE engineering_tasks ADD COLUMN workspace_path VARCHAR(512)"))
        if "run_instructions" not in task_cols:
            conn.execute(text("ALTER TABLE engineering_tasks ADD COLUMN run_instructions TEXT DEFAULT '' NOT NULL"))

    with SessionLocal() as db:
        seed_initial_memory(db)
        seed_curriculum(db)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and closes it afterward."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
