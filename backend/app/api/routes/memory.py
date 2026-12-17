from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_context_service, get_memory_service
from app.db.session import get_db
from app.schemas.memory import (
    ActiveTaskOut,
    ActiveTaskUpsert,
    AssessmentEvidenceCreate,
    AssessmentEvidenceOut,
    ContextDebugInfo,
    EpisodicMemoryOut,
    EpisodicMemoryUpdate,
    LearnerProfileOut,
    LearnerProfileUpdate,
    MemoryAuditLogOut,
    SemanticMemoryOut,
    SemanticMemoryUpdate,
    SkillOut,
)
from app.services.context_service import ContextService
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("/profile", response_model=LearnerProfileOut)
def get_profile(
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> LearnerProfileOut:
    return memory_service.get_profile(db)


@router.put("/profile", response_model=LearnerProfileOut)
def update_profile(
    payload: LearnerProfileUpdate,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> LearnerProfileOut:
    return memory_service.update_profile(db, payload, actor="learner")


@router.get("/skills", response_model=list[SkillOut])
def list_skills(
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> list[SkillOut]:
    return memory_service.list_skills(db)


@router.get("/skills/{slug}/evidence", response_model=list[AssessmentEvidenceOut])
def get_skill_evidence(
    slug: str,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> list[AssessmentEvidenceOut]:
    try:
        return memory_service.list_skill_evidence(db, slug)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/skills/{slug}/evidence", response_model=SkillOut)
def add_skill_evidence(
    slug: str,
    payload: AssessmentEvidenceCreate,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> SkillOut:
    try:
        return memory_service.record_assessment_evidence(db, slug, payload, actor="learner")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/episodic", response_model=list[EpisodicMemoryOut])
def list_episodic(
    domain: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> list[EpisodicMemoryOut]:
    return memory_service.list_episodic_memories(db, domain=domain, limit=limit)


@router.patch("/episodic/{event_id}", response_model=EpisodicMemoryOut)
def correct_episodic(
    event_id: int,
    payload: EpisodicMemoryUpdate,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> EpisodicMemoryOut:
    try:
        return memory_service.correct_episodic_memory(db, event_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/semantic", response_model=list[SemanticMemoryOut])
def list_semantic(
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> list[SemanticMemoryOut]:
    return memory_service.list_semantic_memories(db)


@router.patch("/semantic/{mem_id}", response_model=SemanticMemoryOut)
def correct_semantic(
    mem_id: int,
    payload: SemanticMemoryUpdate,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> SemanticMemoryOut:
    try:
        return memory_service.correct_semantic_memory(db, mem_id, payload.statement)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/task", response_model=ActiveTaskOut | None)
def get_active_task(
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> ActiveTaskOut | None:
    return memory_service.get_active_task(db)


@router.put("/task", response_model=ActiveTaskOut)
def upsert_active_task(
    payload: ActiveTaskUpsert,
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> ActiveTaskOut:
    return memory_service.upsert_active_task(db, payload)


@router.get("/context-preview", response_model=ContextDebugInfo)
def preview_context(
    prompt: str = Query(default=""),
    db: Session = Depends(get_db),
    context_service: ContextService = Depends(get_context_service),
) -> ContextDebugInfo:
    """Return transparency metadata showing what context would be sent to Gemini."""
    return context_service.build_context(db=db, current_user_text=prompt).debug


@router.get("/audit", response_model=list[MemoryAuditLogOut])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> list[MemoryAuditLogOut]:
    return memory_service.list_audit_logs(db, limit=limit)
