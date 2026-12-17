from __future__ import annotations

from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.models.memory import Skill
from app.models.skills import SkillSpacedRepetition, skill_prerequisites


def seed_skill_training_data(db: Session) -> None:
    """Ensure all skills have spaced repetition records and sample prerequisite links."""
    skills = db.scalars(select(Skill)).all()
    if not skills:
        return

    slug_to_skill = {s.slug: s for s in skills}

    for skill in skills:
        sr = db.query(SkillSpacedRepetition).filter(SkillSpacedRepetition.skill_id == skill.id).first()
        if not sr:
            sr = SkillSpacedRepetition(
                skill_id=skill.id,
                interval_days=1,
                ease_factor=2.5,
                repetitions=0,
                next_due_at=datetime.utcnow(),
            )
            db.add(sr)
    db.commit()

    existing_prereqs = db.execute(skill_prerequisites.select()).first()
    if not existing_prereqs:
        sample_links = [
            ("oop", "python"),
            ("numpy", "python"),
            ("pandas", "numpy"),
            ("classical_ml", "python"),
            ("pytorch", "python"),
            ("pytorch", "numpy"),
            ("deep_learning", "pytorch"),
            ("transformers", "deep_learning"),
            ("llm_engineering", "transformers"),
            ("rag", "llm_engineering"),
        ]
        for child_slug, parent_slug in sample_links:
            child = slug_to_skill.get(child_slug)
            parent = slug_to_skill.get(parent_slug)
            if child and parent:
                try:
                    db.execute(
                        skill_prerequisites.insert().values(
                            skill_id=child.id, prerequisite_id=parent.id
                        )
                    )
                except Exception:
                    pass
        db.commit()


def get_all_skills_with_training(db: Session) -> list[Skill]:
    seed_skill_training_data(db)
    return db.scalars(select(Skill).order_by(Skill.id)).all()


def get_skill_by_id(db: Session, skill_id: int) -> Skill | None:
    seed_skill_training_data(db)
    return db.scalar(select(Skill).filter(Skill.id == skill_id))


def get_prerequisite_and_dependent_ids(db: Session, skill_id: int) -> tuple[list[int], list[int]]:
    prereqs = db.scalars(
        select(Skill.id).join(
            skill_prerequisites, skill_prerequisites.c.prerequisite_id == Skill.id
        ).where(skill_prerequisites.c.skill_id == skill_id)
    ).all()

    dependents = db.scalars(
        select(Skill.id).join(
            skill_prerequisites, skill_prerequisites.c.skill_id == Skill.id
        ).where(skill_prerequisites.c.prerequisite_id == skill_id)
    ).all()

    return list(prereqs), list(dependents)


def review_skill_sm2(db: Session, skill_id: int, quality: int) -> SkillSpacedRepetition:
    seed_skill_training_data(db)
    sr = db.query(SkillSpacedRepetition).filter(SkillSpacedRepetition.skill_id == skill_id).first()
    if not sr:
        sr = SkillSpacedRepetition(skill_id=skill_id, interval_days=1, ease_factor=2.5, repetitions=0)
        db.add(sr)
        db.commit()
        db.refresh(sr)

    now = datetime.utcnow()
    q = quality

    if q >= 3:
        if sr.repetitions == 0:
            sr.interval_days = 1
        elif sr.repetitions == 1:
            sr.interval_days = 6
        else:
            sr.interval_days = round(sr.interval_days * sr.ease_factor)
        sr.repetitions += 1
    else:
        sr.repetitions = 0
        sr.interval_days = 1

    new_ef = sr.ease_factor + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    sr.ease_factor = max(1.3, new_ef)

    sr.last_reviewed_at = now
    sr.next_due_at = now + timedelta(days=sr.interval_days)

    db.commit()
    db.refresh(sr)
    return sr
