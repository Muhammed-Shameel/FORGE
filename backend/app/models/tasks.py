from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CurriculumTrack(Base):
    """High-level AI/ML engineering curriculum track (Tracks A-H)."""

    __tablename__ = "curriculum_tracks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(8), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)


class CurriculumTopic(Base):
    """Individual curriculum topic mapped to a skill and difficulty."""

    __tablename__ = "curriculum_topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    track_id: Mapped[int] = mapped_column(ForeignKey("curriculum_tracks.id"), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    skill_slug: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    difficulty_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)


class TopicPrerequisite(Base):
    """Relational prerequisite edge between curriculum topics."""

    __tablename__ = "topic_prerequisites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("curriculum_topics.id"), nullable=False, index=True)
    prerequisite_topic_id: Mapped[int] = mapped_column(
        ForeignKey("curriculum_topics.id"), nullable=False, index=True
    )


class EngineeringTask(Base):
    """Realistic engineering assignment with deterministic lifecycle and rubric."""

    __tablename__ = "engineering_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ticket_key: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    short_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    engineering_scenario: Mapped[str] = mapped_column(Text, default="", nullable=False)
    role_context: Mapped[str] = mapped_column(String(128), default="Junior AI/ML Engineer", nullable=False)
    technical_domain: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    track_code: Mapped[str] = mapped_column(String(8), default="A", nullable=False, index=True)
    topic_slug: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    difficulty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    learning_objectives_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    prerequisites_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    background_info: Mapped[str] = mapped_column(Text, default="", nullable=False)
    required_investigation_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    documentation_refs_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    relevant_files_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    implementation_requirements_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    constraints_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    acceptance_criteria_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    expected_deliverables_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    verification_instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    estimated_effort: Mapped[str] = mapped_column(String(64), default="45-60 mins", nullable=False)
    assessment_rubric_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    status: Mapped[str] = mapped_column(String(32), default="Available", nullable=False, index=True)
    current_stage: Mapped[str] = mapped_column(String(64), default="LEVEL 1 — Investigation", nullable=False)
    verified_requirements_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    learner_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    hints_used_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_hint_level_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    workflow_stage: Mapped[str] = mapped_column(
        String(64), default="1_ticket_assignment", nullable=False
    )
    assignment_category: Mapped[str] = mapped_column(
        String(64), default="debugging", nullable=False
    )
    starter_template_slug: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    workspace_id: Mapped[int | None] = mapped_column(
        ForeignKey("workspaces.id"), nullable=True, index=True
    )
    workspace_path: Mapped[str | None] = mapped_column(
        String(512), nullable=True
    )
    run_instructions: Mapped[str] = mapped_column(
        Text, default="", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )


class TaskStateTransition(Base):
    """Audit log of deterministic task status transitions."""

    __tablename__ = "task_state_transitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("engineering_tasks.id"), nullable=False, index=True)
    from_status: Mapped[str] = mapped_column(String(32), nullable=False)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor: Mapped[str] = mapped_column(String(32), default="learner", nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class TaskHintLog(Base):
    """Tracks progressive hints requested and delivered per task."""

    __tablename__ = "task_hint_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("engineering_tasks.id"), nullable=False, index=True)
    hint_level: Mapped[int] = mapped_column(Integer, nullable=False)
    hint_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class TaskSubmission(Base):
    """Learner submission with verification evidence and explanation."""

    __tablename__ = "task_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("engineering_tasks.id"), nullable=False, index=True)
    submission_summary: Mapped[str] = mapped_column(Text, nullable=False)
    code_or_diff: Mapped[str] = mapped_column(Text, default="", nullable=False)
    verification_evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    verification_output: Mapped[str] = mapped_column(Text, default="", nullable=False)
    learner_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class TaskReview(Base):
    """Structured senior engineer code & understanding review."""

    __tablename__ = "task_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("engineering_tasks.id"), nullable=False, index=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("task_submissions.id"), nullable=False, index=True)
    overall_outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    done_correctly_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    problems_identified_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    missing_requirements_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    code_quality_notes_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    improvement_suggestions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    understanding_questions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    recommended_next_action: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class TaskPlan(Base):
    """Learner's investigation notes, implementation plan, and mentor plan review."""

    __tablename__ = "task_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("engineering_tasks.id"), nullable=False, index=True)
    investigation_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    problem_understanding: Mapped[str] = mapped_column(Text, default="", nullable=False)
    likely_cause: Mapped[str] = mapped_column(Text, default="", nullable=False)
    files_to_modify_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    proposed_solution: Mapped[str] = mapped_column(Text, default="", nullable=False)
    potential_risks: Mapped[str] = mapped_column(Text, default="", nullable=False)
    testing_plan: Mapped[str] = mapped_column(Text, default="", nullable=False)
    mentor_approved: Mapped[bool] = mapped_column(Integer, default=0, nullable=False)
    mentor_feedback: Mapped[str] = mapped_column(Text, default="", nullable=False)
    follow_up_questions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class TaskTestRun(Base):
    """Recorded test execution results and learner explanation for a ticket."""

    __tablename__ = "task_test_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("engineering_tasks.id"), nullable=False, index=True)
    test_scope: Mapped[str] = mapped_column(String(256), nullable=False)
    passed: Mapped[bool] = mapped_column(Integer, default=0, nullable=False)
    output_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    learner_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class TaskTeachBack(Base):
    """Teach-back questions, learner answers, and understanding evaluation."""

    __tablename__ = "task_teach_backs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("engineering_tasks.id"), nullable=False, index=True)
    questions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    learner_answers_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    conceptual_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accuracy_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reasoning_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passed: Mapped[bool] = mapped_column(Integer, default=0, nullable=False)
    mentor_feedback: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
