from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class LearnerProfile(Base):
    """Stable, learner-editable profile. AI must never overwrite user-provided facts."""

    __tablename__ = "learner_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    display_name: Mapped[str] = mapped_column(String(128), default="Learner", nullable=False)
    background: Mapped[str] = mapped_column(Text, default="", nullable=False)
    programming_experience: Mapped[str] = mapped_column(Text, default="", nullable=False)
    technical_interests: Mapped[str] = mapped_column(Text, default="", nullable=False)
    learning_objectives: Mapped[str] = mapped_column(Text, default="", nullable=False)
    long_term_goals: Mapped[str] = mapped_column(Text, default="", nullable=False)
    preferred_teaching_approach: Mapped[str] = mapped_column(
        String(256), default="Socratic questioning with progressive hints", nullable=False
    )
    current_engineering_level: Mapped[str] = mapped_column(
        String(128), default="Junior AI/ML Engineer", nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )


class Skill(Base):
    """Structured registry of 20 core AI/ML engineering competencies."""

    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(128), nullable=False)
    proficiency_state: Mapped[str] = mapped_column(
        String(32), default="Not introduced", nullable=False
    )
    confidence_level: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    demonstrated_competencies_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    known_weaknesses_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    last_assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    successful_demonstrations: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    revision_priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class AssessmentEvidence(Base):
    """Evidence-backed assessment record separating assistance level and verification."""

    __tablename__ = "assessment_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id"), nullable=False, index=True)
    session_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    task_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    assistance_level: Mapped[str] = mapped_column(String(32), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="ai_observation", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class EpisodicMemory(Base):
    """Meaningful learning events from engineering sessions (not raw chat transcripts)."""

    __tablename__ = "episodic_memories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    task_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    domain: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), default="neutral", nullable=False)
    skill_refs_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="ai_observation", nullable=False)
    is_corrected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class SemanticMemory(Base):
    """Consolidated knowledge about the learner per technical domain."""

    __tablename__ = "semantic_memories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    domain: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="ai_observation", nullable=False)
    supporting_event_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )


class ActiveTask(Base):
    """Active engineering assignment state surviving restarts."""

    __tablename__ = "active_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    domain: Mapped[str] = mapped_column(String(64), default="Python", nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(64), default="LEVEL 1 — Investigation", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    completed_steps_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    outstanding_requirements_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    relevant_files_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    previous_attempts_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    mentor_feedback: Mapped[str] = mapped_column(Text, default="", nullable=False)
    next_expected_action: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )


class LearningSession(Base):
    """Session lifecycle and handoff summary for continuity across restarts."""

    __tablename__ = "learning_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    active_task_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    active_task_title: Mapped[str | None] = mapped_column(String(256), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_outcomes_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    unresolved_questions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    next_action: Mapped[str | None] = mapped_column(Text, nullable=True)


class MemoryAuditLog(Base):
    """Audit trail of profile, skill, and memory changes (including rejected AI proposals)."""

    __tablename__ = "memory_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    actor: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    field_name: Mapped[str] = mapped_column(String(64), nullable=False)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
