from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_mentor_service
from app.db.session import get_db
from app.schemas.mentor import ChatRequest, ChatResponse, MentorMessageOut, MentorStatsOut
from app.services.gemini_service import (
    GeminiConfigurationError,
    GeminiRateLimitError,
    GeminiServiceError,
    GeminiTimeoutError,
)
from app.services.mentor_service import MentorService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/mentor", tags=["mentor"])


@router.post("/chat", response_model=ChatResponse)
def mentor_chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    mentor_service: MentorService = Depends(get_mentor_service),
) -> ChatResponse:
    """Send a message to the Senior AI/ML Engineering Mentor and persist the exchange."""
    try:
        return mentor_service.chat(db=db, user_text=payload.message)
    except GeminiConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except GeminiRateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except GeminiTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        logger.error("Mentor chat Gemini error: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/history", response_model=list[MentorMessageOut])
def get_mentor_history(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    mentor_service: MentorService = Depends(get_mentor_service),
) -> list[MentorMessageOut]:
    """Return recent mentor chat messages in chronological order."""
    return mentor_service.get_history(db=db, limit=limit)


@router.get("/stats", response_model=MentorStatsOut)
def get_mentor_stats(
    db: Session = Depends(get_db),
    mentor_service: MentorService = Depends(get_mentor_service),
) -> MentorStatsOut:
    """Return aggregated message and token usage statistics."""
    return mentor_service.get_stats(db=db)
