from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_session_service
from app.db.session import get_db
from app.schemas.memory import (
    LearningSessionOut,
    SessionEndRequest,
    SessionStartResponse,
)
from app.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("", response_model=list[LearningSessionOut])
def list_sessions(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    session_service: SessionService = Depends(get_session_service),
) -> list[LearningSessionOut]:
    return session_service.list_sessions(db, limit=limit)


@router.get("/current", response_model=LearningSessionOut | None)
def get_current_session(
    db: Session = Depends(get_db),
    session_service: SessionService = Depends(get_session_service),
) -> LearningSessionOut | None:
    return session_service.get_current_or_latest(db)


@router.post("/start", response_model=SessionStartResponse)
def start_session(
    db: Session = Depends(get_db),
    session_service: SessionService = Depends(get_session_service),
) -> SessionStartResponse:
    return session_service.start_session(db)


@router.post("/end", response_model=LearningSessionOut)
def end_session(
    payload: SessionEndRequest | None = None,
    db: Session = Depends(get_db),
    session_service: SessionService = Depends(get_session_service),
) -> LearningSessionOut:
    try:
        return session_service.end_session(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/resume", response_model=SessionStartResponse)
def resume_session(
    db: Session = Depends(get_db),
    session_service: SessionService = Depends(get_session_service),
) -> SessionStartResponse:
    return session_service.resume_session(db)
