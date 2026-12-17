from __future__ import annotations

import logging
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.mentor import HealthOut

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthOut:
    """Return service health, database connectivity, and safe Gemini configuration status."""
    database_ok = False
    try:
        db.execute(text("SELECT 1"))
        database_ok = True
    except Exception as exc:
        logger.error("Database health check failed: %s", exc)

    return HealthOut(
        status="ok" if database_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        database_ok=database_ok,
        gemini_configured=settings.is_gemini_configured,
        gemini_model=settings.gemini_model,
    )
