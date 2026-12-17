from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.memory import (
    ActiveTask,
    AssessmentEvidence,
    EpisodicMemory,
    LearnerProfile,
    MemoryAuditLog,
    SemanticMemory,
    Skill,
)
from app.schemas.memory import (
    ActiveTaskOut,
    ActiveTaskUpsert,
    AssessmentEvidenceCreate,
    AssessmentEvidenceOut,
    EpisodicMemoryOut,
    EpisodicMemoryUpdate,
    LearnerProfileOut,
    LearnerProfileUpdate,
    MemoryAuditLogOut,
    MemoryProposal,
    SemanticMemoryOut,
    SkillOut,
)

logger = logging.getLogger(__name__)

PROFICIENCY_LADDER = [
    "Not introduced",
    "Introduced",
    "Practising",
    "Developing",
    "Competent",
    "Proficient",
]

INITIAL_SKILLS: list[tuple[str, str, str]] = [
    ("python", "Python", "Core Programming"),
    ("oop", "Object-oriented programming", "Core Programming"),
    ("dsa", "Data structures and algorithms", "Core Programming"),
    ("numpy", "NumPy", "Data & Math"),
    ("pandas", "Pandas", "Data & Math"),
    ("sql", "SQL", "Data & Math"),
    ("math_ml", "Mathematics for machine learning", "Data & Math"),
    ("prob_stats", "Probability and statistics", "Data & Math"),
    ("classical_ml", "Classical machine learning", "Machine Learning"),
    ("pytorch", "PyTorch", "Deep Learning"),
    ("deep_learning", "Deep learning", "Deep Learning"),
    ("computer_vision", "Computer vision", "Applied AI"),
    ("nlp", "NLP", "Applied AI"),
    ("transformers", "Transformers", "LLMs & Modern AI"),
    ("llm_engineering", "LLM engineering", "LLMs & Modern AI"),
    ("rag", "RAG", "LLMs & Modern AI"),
    ("data_engineering", "Data engineering", "Systems & MLOps"),
    ("mlops", "MLOps", "Systems & MLOps"),
    ("model_optimization", "Model optimization", "Systems & MLOps"),
    ("swe_git", "Software engineering and Git", "Core Engineering"),
]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _loads_list(raw: str) -> list:
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except json.JSONDecodeError:
        return []


def _dumps_list(items: list) -> str:
    return json.dumps(items, ensure_ascii=False)


def seed_initial_memory(db: Session) -> None:
    """Idempotently seed default LearnerProfile and the 20 core Skill categories."""
    profile = db.scalar(select(LearnerProfile).limit(1))
    if profile is None:
        db.add(LearnerProfile())
        db.flush()

    existing_slugs = set(db.scalars(select(Skill.slug)).all())
    for slug, name, category in INITIAL_SKILLS:
        if slug not in existing_slugs:
            db.add(Skill(slug=slug, name=name, category=category))
    db.commit()


class UnauthorizedMemoryMutationError(PermissionError):
    """Raised when an untrusted actor attempts to modify protected learner fields."""


class MemoryService:
    """Manages persistent learner profile, skill registry, episodic/semantic memory, and audit logs."""

    def _audit(
        self,
        db: Session,
        entity_type: str,
        entity_id: int,
        actor: str,
        action: str,
        field_name: str,
        old_value: str | None,
        new_value: str | None,
    ) -> None:
        db.add(
            MemoryAuditLog(
                entity_type=entity_type,
                entity_id=entity_id,
                actor=actor,
                action=action,
                field_name=field_name,
                old_value=old_value,
                new_value=new_value,
            )
        )

    # --- Learner Profile ---

    def get_profile(self, db: Session) -> LearnerProfileOut:
        profile = db.scalar(select(LearnerProfile).limit(1))
        if profile is None:
            seed_initial_memory(db)
            profile = db.scalar(select(LearnerProfile).limit(1))
        return LearnerProfileOut.model_validate(profile)

    def update_profile(
        self,
        db: Session,
        patch: LearnerProfileUpdate,
        actor: str = "learner",
    ) -> LearnerProfileOut:
        profile = db.scalar(select(LearnerProfile).limit(1))
        if profile is None:
            seed_initial_memory(db)
            profile = db.scalar(select(LearnerProfile).limit(1))
        assert profile is not None

        if actor != "learner":
            self._audit(
                db,
                entity_type="learner_profile",
                entity_id=profile.id,
                actor=actor,
                action="rejected_proposal",
                field_name="*",
                old_value=None,
                new_value=patch.model_dump_json(exclude_none=True),
            )
            db.commit()
            raise UnauthorizedMemoryMutationError(
                "Only the learner may modify user-provided profile fields."
            )

        updates = patch.model_dump(exclude_none=True)
        for field, new_val in updates.items():
            old_val = getattr(profile, field)
            if old_val != new_val:
                setattr(profile, field, new_val)
                self._audit(
                    db,
                    entity_type="learner_profile",
                    entity_id=profile.id,
                    actor="learner",
                    action="update",
                    field_name=field,
                    old_value=str(old_val),
                    new_value=str(new_val),
                )
        db.commit()
        db.refresh(profile)
        return LearnerProfileOut.model_validate(profile)

    # --- Skill Registry & Assessment Engine ---

    def _to_skill_out(self, skill: Skill) -> SkillOut:
        return SkillOut(
            id=skill.id,
            slug=skill.slug,
            name=skill.name,
            category=skill.category,
            proficiency_state=skill.proficiency_state,
            confidence_level=skill.confidence_level,
            demonstrated_competencies=_loads_list(skill.demonstrated_competencies_json),
            known_weaknesses=_loads_list(skill.known_weaknesses_json),
            last_assessed_at=skill.last_assessed_at,
            successful_demonstrations=skill.successful_demonstrations,
            failed_attempts=skill.failed_attempts,
            revision_priority=skill.revision_priority,
        )

    def list_skills(self, db: Session) -> list[SkillOut]:
        skills = list(db.scalars(select(Skill).order_by(Skill.id)).all())
        return [self._to_skill_out(s) for s in skills]

    def list_skill_evidence(self, db: Session, slug: str) -> list[AssessmentEvidenceOut]:
        skill = db.scalar(select(Skill).where(Skill.slug == slug))
        if skill is None:
            raise ValueError(f"Unknown skill slug: {slug}")
        rows = list(
            db.scalars(
                select(AssessmentEvidence)
                .where(AssessmentEvidence.skill_id == skill.id)
                .order_by(AssessmentEvidence.id.desc())
            ).all()
        )
        return [AssessmentEvidenceOut.model_validate(r) for r in rows]

    def record_assessment_evidence(
        self,
        db: Session,
        slug: str,
        data: AssessmentEvidenceCreate,
        competency_note: str | None = None,
        weakness_note: str | None = None,
        actor: str = "system",
    ) -> SkillOut:
        """Record evidence and update skill state without arbitrary score inflation."""
        skill = db.scalar(select(Skill).where(Skill.slug == slug))
        if skill is None:
            raise ValueError(f"Unknown skill slug: {slug}")

        evidence = AssessmentEvidence(
            skill_id=skill.id,
            session_id=data.session_id,
            task_id=data.task_id,
            evidence_type=data.evidence_type,
            assistance_level=data.assistance_level,
            outcome=data.outcome,
            summary=data.summary,
            source=data.source,
        )
        db.add(evidence)

        old_state = skill.proficiency_state
        current_idx = (
            PROFICIENCY_LADDER.index(old_state)
            if old_state in PROFICIENCY_LADDER
            else 0
        )

        # Evidence-based progression rules (prevents score inflation from copied/guided code)
        if data.outcome == "passed":
            if data.assistance_level in ("independent", "conceptual_hint"):
                skill.successful_demonstrations += 1
                # Advance based on verified independent/conceptual demonstrations
                if current_idx == 0:
                    current_idx = 2  # Not introduced -> Practising
                elif current_idx == 1:
                    current_idx = 2  # Introduced -> Practising
                elif current_idx == 2 and skill.successful_demonstrations >= 1:
                    current_idx = 3  # Developing
                elif current_idx == 3 and skill.successful_demonstrations >= 2 and data.assistance_level == "independent":
                    current_idx = 4  # Competent
                elif current_idx == 4 and skill.successful_demonstrations >= 4 and data.assistance_level == "independent":
                    current_idx = 5  # Proficient
                skill.confidence_level = min(1.0, round(skill.confidence_level + 0.15, 2))
                skill.revision_priority = max(0, skill.revision_priority - 1)
            else:
                # Heavy assistance (detailed_hint, worked_example, full_solution):
                # Only mark as Introduced if previously Not introduced; never inflate further.
                if current_idx == 0:
                    current_idx = 1
                skill.confidence_level = min(0.4, round(skill.confidence_level + 0.05, 2))
        elif data.outcome == "partial":
            if current_idx == 0:
                current_idx = 1
            skill.confidence_level = min(1.0, round(skill.confidence_level + 0.05, 2))
        else:  # failed
            skill.failed_attempts += 1
            if current_idx == 0:
                current_idx = 1
            skill.revision_priority = min(2, skill.revision_priority + 1)

        new_state = PROFICIENCY_LADDER[current_idx]
        skill.proficiency_state = new_state
        skill.last_assessed_at = _utc_now()

        if competency_note and data.outcome == "passed" and data.assistance_level in ("independent", "conceptual_hint"):
            comps = _loads_list(skill.demonstrated_competencies_json)
            if competency_note not in comps:
                comps.append(competency_note)
                skill.demonstrated_competencies_json = _dumps_list(comps[-15:])

        if weakness_note:
            weaks = _loads_list(skill.known_weaknesses_json)
            if weakness_note not in weaks:
                weaks.append(weakness_note)
                skill.known_weaknesses_json = _dumps_list(weaks[-15:])

        if old_state != new_state:
            self._audit(
                db,
                entity_type="skill",
                entity_id=skill.id,
                actor=actor,
                action="update",
                field_name="proficiency_state",
                old_value=old_state,
                new_value=new_state,
            )

        db.commit()
        db.refresh(skill)
        return self._to_skill_out(skill)

    # --- Episodic & Semantic Memory ---

    def _to_episodic_out(self, row: EpisodicMemory) -> EpisodicMemoryOut:
        return EpisodicMemoryOut(
            id=row.id,
            session_id=row.session_id,
            task_id=row.task_id,
            domain=row.domain,
            event_type=row.event_type,
            description=row.description,
            outcome=row.outcome,
            skill_refs=_loads_list(row.skill_refs_json),
            source=row.source,
            is_corrected=row.is_corrected,
            created_at=row.created_at,
        )

    def record_episodic_memory(
        self,
        db: Session,
        domain: str,
        event_type: str,
        description: str,
        outcome: str = "neutral",
        skill_refs: list[str] | None = None,
        session_id: int | None = None,
        task_id: int | None = None,
        source: str = "ai_observation",
    ) -> EpisodicMemoryOut:
        row = EpisodicMemory(
            session_id=session_id,
            task_id=task_id,
            domain=domain.strip(),
            event_type=event_type.strip(),
            description=description.strip(),
            outcome=outcome,
            skill_refs_json=_dumps_list(skill_refs or []),
            source=source,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return self._to_episodic_out(row)

    def list_episodic_memories(
        self, db: Session, domain: str | None = None, limit: int = 50
    ) -> list[EpisodicMemoryOut]:
        stmt = select(EpisodicMemory).order_by(EpisodicMemory.id.desc()).limit(min(max(1, limit), 200))
        if domain:
            stmt = (
                select(EpisodicMemory)
                .where(EpisodicMemory.domain == domain)
                .order_by(EpisodicMemory.id.desc())
                .limit(min(max(1, limit), 200))
            )
        rows = list(db.scalars(stmt).all())
        return [self._to_episodic_out(r) for r in rows]

    def correct_episodic_memory(
        self, db: Session, event_id: int, patch: EpisodicMemoryUpdate
    ) -> EpisodicMemoryOut:
        row = db.get(EpisodicMemory, event_id)
        if row is None:
            raise ValueError(f"Episodic memory {event_id} not found")
        updates = patch.model_dump(exclude_none=True)
        for field, val in updates.items():
            old_val = getattr(row, field)
            setattr(row, field, val)
            self._audit(
                db,
                entity_type="episodic_memory",
                entity_id=row.id,
                actor="learner",
                action="correct",
                field_name=field,
                old_value=str(old_val),
                new_value=str(val),
            )
        row.is_corrected = True
        row.source = "user_corrected"
        db.commit()
        db.refresh(row)
        return self._to_episodic_out(row)

    def _to_semantic_out(self, row: SemanticMemory) -> SemanticMemoryOut:
        return SemanticMemoryOut(
            id=row.id,
            domain=row.domain,
            statement=row.statement,
            confidence=row.confidence,
            source=row.source,
            supporting_event_ids=_loads_list(row.supporting_event_ids_json),
            updated_at=row.updated_at,
        )

    def upsert_semantic_memory(
        self,
        db: Session,
        domain: str,
        statement: str,
        source: str = "ai_observation",
        supporting_event_ids: list[int] | None = None,
        confidence: float = 0.6,
    ) -> SemanticMemoryOut:
        clean_domain = domain.strip()
        existing = db.scalar(select(SemanticMemory).where(SemanticMemory.domain == clean_domain))
        if existing is None:
            row = SemanticMemory(
                domain=clean_domain,
                statement=statement.strip(),
                confidence=confidence,
                source=source,
                supporting_event_ids_json=_dumps_list(supporting_event_ids or []),
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            return self._to_semantic_out(row)

        old_stmt = existing.statement
        existing.statement = statement.strip()
        existing.source = source
        existing.confidence = confidence
        if supporting_event_ids:
            merged = sorted(set(_loads_list(existing.supporting_event_ids_json) + supporting_event_ids))
            existing.supporting_event_ids_json = _dumps_list(merged[-20:])
        self._audit(
            db,
            entity_type="semantic_memory",
            entity_id=existing.id,
            actor="mentor_ai" if source == "ai_observation" else "learner",
            action="update",
            field_name="statement",
            old_value=old_stmt,
            new_value=existing.statement,
        )
        db.commit()
        db.refresh(existing)
        return self._to_semantic_out(existing)

    def list_semantic_memories(self, db: Session) -> list[SemanticMemoryOut]:
        rows = list(db.scalars(select(SemanticMemory).order_by(SemanticMemory.domain)).all())
        return [self._to_semantic_out(r) for r in rows]

    def correct_semantic_memory(
        self, db: Session, mem_id: int, statement: str
    ) -> SemanticMemoryOut:
        row = db.get(SemanticMemory, mem_id)
        if row is None:
            raise ValueError(f"Semantic memory {mem_id} not found")
        old_stmt = row.statement
        row.statement = statement.strip()
        row.source = "user_corrected"
        row.confidence = 1.0
        self._audit(
            db,
            entity_type="semantic_memory",
            entity_id=row.id,
            actor="learner",
            action="correct",
            field_name="statement",
            old_value=old_stmt,
            new_value=row.statement,
        )
        db.commit()
        db.refresh(row)
        return self._to_semantic_out(row)

    # --- Active Task Memory ---

    def _to_task_out(self, row: ActiveTask) -> ActiveTaskOut:
        return ActiveTaskOut(
            id=row.id,
            title=row.title,
            domain=row.domain,
            stage=row.stage,
            status=row.status,
            completed_steps=_loads_list(row.completed_steps_json),
            outstanding_requirements=_loads_list(row.outstanding_requirements_json),
            relevant_files=_loads_list(row.relevant_files_json),
            previous_attempts=_loads_list(row.previous_attempts_json),
            mentor_feedback=row.mentor_feedback,
            next_expected_action=row.next_expected_action,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def get_active_task(self, db: Session) -> ActiveTaskOut | None:
        row = db.scalar(
            select(ActiveTask)
            .where(ActiveTask.status == "active")
            .order_by(ActiveTask.id.desc())
            .limit(1)
        )
        return self._to_task_out(row) if row else None

    def upsert_active_task(self, db: Session, data: ActiveTaskUpsert) -> ActiveTaskOut:
        current = db.scalar(
            select(ActiveTask)
            .where(ActiveTask.status == "active")
            .order_by(ActiveTask.id.desc())
            .limit(1)
        )
        if current is None:
            row = ActiveTask(
                title=data.title,
                domain=data.domain,
                stage=data.stage,
                status="active",
                completed_steps_json=_dumps_list(data.completed_steps),
                outstanding_requirements_json=_dumps_list(data.outstanding_requirements),
                relevant_files_json=_dumps_list(data.relevant_files),
                previous_attempts_json=_dumps_list(data.previous_attempts),
                mentor_feedback=data.mentor_feedback,
                next_expected_action=data.next_expected_action,
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            return self._to_task_out(row)

        current.title = data.title
        current.domain = data.domain
        current.stage = data.stage
        current.completed_steps_json = _dumps_list(data.completed_steps)
        current.outstanding_requirements_json = _dumps_list(data.outstanding_requirements)
        current.relevant_files_json = _dumps_list(data.relevant_files)
        current.previous_attempts_json = _dumps_list(data.previous_attempts)
        current.mentor_feedback = data.mentor_feedback
        current.next_expected_action = data.next_expected_action
        db.commit()
        db.refresh(current)
        return self._to_task_out(current)

    # --- Validated AI Proposal Pipeline ---

    def apply_mentor_proposal(
        self,
        db: Session,
        proposal: MemoryProposal,
        session_id: int | None = None,
    ) -> None:
        """Validate and persist AI-proposed memory updates, blocking unauthorized profile edits."""
        if proposal.profile_override_attempt:
            profile = self.get_profile(db)
            self._audit(
                db,
                entity_type="learner_profile",
                entity_id=profile.id,
                actor="mentor_ai",
                action="rejected_proposal",
                field_name="profile_override_attempt",
                old_value=None,
                new_value=json.dumps(proposal.profile_override_attempt),
            )
            db.commit()
            logger.warning("Rejected AI attempt to overwrite learner profile fields.")

        active_task = db.scalar(
            select(ActiveTask).where(ActiveTask.status == "active").order_by(ActiveTask.id.desc()).limit(1)
        )
        task_id = active_task.id if active_task else None

        created_event_ids: list[int] = []
        for ev in proposal.new_events:
            created = self.record_episodic_memory(
                db=db,
                domain=ev.domain,
                event_type=ev.event_type,
                description=ev.description,
                outcome=ev.outcome,
                skill_refs=ev.skill_refs,
                session_id=session_id,
                task_id=task_id,
                source="ai_observation",
            )
            created_event_ids.append(created.id)

        for su in proposal.skill_updates:
            try:
                self.record_assessment_evidence(
                    db=db,
                    slug=su.skill_slug,
                    data=AssessmentEvidenceCreate(
                        evidence_type=su.evidence_type,
                        assistance_level=su.assistance_level,
                        outcome=su.outcome,
                        summary=su.summary,
                        session_id=session_id,
                        task_id=task_id,
                        source="ai_observation",
                    ),
                    competency_note=su.competency_note,
                    weakness_note=su.weakness_note,
                    actor="mentor_ai",
                )
            except ValueError as exc:
                logger.warning("Skipping unknown skill slug in AI proposal: %s", exc)

        if proposal.semantic_update:
            self.upsert_semantic_memory(
                db=db,
                domain=proposal.semantic_update.domain,
                statement=proposal.semantic_update.statement,
                source="ai_observation",
                supporting_event_ids=created_event_ids,
            )

        if proposal.task_progress and active_task is not None:
            tp = proposal.task_progress
            if tp.stage:
                active_task.stage = tp.stage
            if tp.completed_step:
                steps = _loads_list(active_task.completed_steps_json)
                if tp.completed_step not in steps:
                    steps.append(tp.completed_step)
                    active_task.completed_steps_json = _dumps_list(steps)
            if tp.mentor_feedback:
                active_task.mentor_feedback = tp.mentor_feedback
            if tp.next_expected_action:
                active_task.next_expected_action = tp.next_expected_action
            db.commit()

    def list_audit_logs(self, db: Session, limit: int = 50) -> list[MemoryAuditLogOut]:
        rows = list(
            db.scalars(
                select(MemoryAuditLog).order_by(MemoryAuditLog.id.desc()).limit(min(max(1, limit), 200))
            ).all()
        )
        return [MemoryAuditLogOut.model_validate(r) for r in rows]
