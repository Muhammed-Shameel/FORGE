from __future__ import annotations

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.services.context_service import ContextService
from app.services.gemini_service import GeminiService
from app.services.memory_service import MemoryService
from app.services.mentor_service import MentorService
from app.services.repo_service import RepoService
from app.services.session_service import SessionService
from app.services.task_service import TaskService


def get_gemini_service(settings: Settings = Depends(get_settings)) -> GeminiService:
    """Provide a GeminiService instance configured with application settings."""
    return GeminiService(settings=settings)


def get_memory_service() -> MemoryService:
    """Provide a MemoryService instance."""
    return MemoryService()


def get_context_service(settings: Settings = Depends(get_settings)) -> ContextService:
    """Provide a ContextService instance."""
    return ContextService(settings=settings)


def get_session_service(settings: Settings = Depends(get_settings)) -> SessionService:
    """Provide a SessionService instance."""
    return SessionService(settings=settings)


def get_task_service(
    settings: Settings = Depends(get_settings),
    gemini_service: GeminiService = Depends(get_gemini_service),
    memory_service: MemoryService = Depends(get_memory_service),
) -> TaskService:
    """Provide a TaskService instance."""
    return TaskService(
        settings=settings,
        gemini_service=gemini_service,
        memory_service=memory_service,
    )


def get_repo_service() -> RepoService:
    """Provide a RepoService instance."""
    return RepoService()


def get_mentor_service(
    settings: Settings = Depends(get_settings),
    gemini_service: GeminiService = Depends(get_gemini_service),
    context_service: ContextService = Depends(get_context_service),
    memory_service: MemoryService = Depends(get_memory_service),
    session_service: SessionService = Depends(get_session_service),
) -> MentorService:
    """Provide a MentorService instance."""
    return MentorService(
        settings=settings,
        gemini_service=gemini_service,
        context_service=context_service,
        memory_service=memory_service,
        session_service=session_service,
    )
