from __future__ import annotations

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import health, memory, mentor, sessions, settings as settings_routes, skills, tasks, workspace
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.session import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    app_settings = get_settings()
    setup_logging(app_settings.log_level)
    logger = logging.getLogger(__name__)
    logger.info("Starting %s v%s", app_settings.app_name, app_settings.app_version)
    init_db()
    logger.info("Database initialized; Gemini model=%s", app_settings.gemini_model)
    yield
    logger.info("Shutting down %s", app_settings.app_name)


def create_app() -> FastAPI:
    """Application factory for FORGE backend."""
    app_settings = get_settings()

    app = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        description="Local-first AI/ML Engineering Mentor",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(mentor.router, prefix="/api")
    app.include_router(memory.router, prefix="/api")
    app.include_router(sessions.router, prefix="/api")
    app.include_router(tasks.router, prefix="/api")
    app.include_router(skills.router, prefix="/api")
    app.include_router(workspace.router, prefix="/api")
    app.include_router(settings_routes.router, prefix="/api")

    return app


app = create_app()
