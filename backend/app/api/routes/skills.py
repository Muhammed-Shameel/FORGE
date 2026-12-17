from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.skills import SkillResponse, SkillReviewRequest, SpacedRepetitionResponse
from app.services import skill_service


router = APIRouter(prefix="/skills-training", tags=["skills-training"])


def _to_skill_response(db: Session, skill) -> SkillResponse:
    prereqs, dependents = skill_service.get_prerequisite_and_dependent_ids(db, skill.id)
    sr = db.query(skill_service.SkillSpacedRepetition).filter(
        skill_service.SkillSpacedRepetition.skill_id == skill.id
    ).first()
    return SkillResponse(
        id=skill.id,
        code=skill.slug,
        title=skill.name,
        description=f"Category: {skill.category} | Proficiency: {skill.proficiency_state}",
        category=skill.category,
        difficulty="intermediate",
        track_id=None,
        prerequisite_ids=prereqs,
        dependent_ids=dependents,
        spaced_repetition=SpacedRepetitionResponse.model_validate(sr) if sr else None,
    )


@router.get("", response_model=list[SkillResponse])
def list_skills_training(db: Session = Depends(get_db)):
    """List all skills with their dependency graph and spaced repetition status."""
    skills = skill_service.get_all_skills_with_training(db)
    return [_to_skill_response(db, s) for s in skills]


@router.get("/due", response_model=list[SkillResponse])
def list_due_skills(db: Session = Depends(get_db)):
    """List skills currently due for spaced repetition review."""
    from datetime import datetime
    skills = skill_service.get_all_skills_with_training(db)
    now = datetime.utcnow()
    due = []
    for s in skills:
        sr = db.query(skill_service.SkillSpacedRepetition).filter(
            skill_service.SkillSpacedRepetition.skill_id == s.id
        ).first()
        if sr and sr.next_due_at <= now:
            due.append(s)
    return [_to_skill_response(db, s) for s in due]


@router.post("/{skill_id}/review", response_model=SpacedRepetitionResponse)
def review_skill(skill_id: int, payload: SkillReviewRequest, db: Session = Depends(get_db)):
    """Submit a spaced repetition review (SM-2 quality 0-5) for a skill."""
    skill = skill_service.get_skill_by_id(db, skill_id)
    if not skill:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found")
    sr = skill_service.review_skill_sm2(db, skill_id, payload.quality)
    return SpacedRepetitionResponse.model_validate(sr)
