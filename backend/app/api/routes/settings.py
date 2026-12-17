from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_gemini_service
from app.core.config import Settings, get_settings
from app.prompts.mentor_system import PROMPT_VERSION
from app.schemas.mentor import ConnectionTestOut, SettingsOut
from app.services.gemini_service import GeminiService, GeminiServiceError

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
def read_settings(settings: Settings = Depends(get_settings)) -> SettingsOut:
    """Return safe, non-secret configuration for the UI."""
    return SettingsOut(
        gemini_configured=settings.is_gemini_configured,
        gemini_model=settings.gemini_model,
        gemini_timeout_seconds=settings.gemini_timeout_seconds,
        mentor_recent_history_limit=settings.mentor_recent_history_limit,
        prompt_version=PROMPT_VERSION,
    )


@router.post("/test-connection", response_model=ConnectionTestOut)
def test_gemini_connection(
    settings: Settings = Depends(get_settings),
    gemini_service: GeminiService = Depends(get_gemini_service),
) -> ConnectionTestOut:
    """Verify that the configured Gemini API key and model respond successfully."""
    try:
        ok, message, total_tokens = gemini_service.test_connection()
        return ConnectionTestOut(
            ok=ok,
            model_name=settings.gemini_model,
            message=message,
            total_tokens=total_tokens,
        )
    except GeminiServiceError as exc:
        return ConnectionTestOut(
            ok=False,
            model_name=settings.gemini_model,
            message=str(exc),
            total_tokens=0,
        )
