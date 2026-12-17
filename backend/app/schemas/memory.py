from __future__ import annotations

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


ProficiencyState = Literal[
    "Not introduced",
    "Introduced",
    "Practising",
    "Developing",
    "Competent",
    "Proficient",
]

AssistanceLevel = Literal[
    "independent",
    "conceptual_hint",
    "detailed_hint",
    "worked_example",
    "full_solution",
]

EvidenceType = Literal[
    "independent_implementation",
    "code_explanation",
    "debugging",
    "technical_reasoning",
    "new_problem_application",
]

EvidenceOutcome = Literal["passed", "partial", "failed"]


class LearnerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    display_name: str
    background: str
    programming_experience: str
    technical_interests: str
    learning_objectives: str
    long_term_goals: str
    preferred_teaching_approach: str
    current_engineering_level: str
    updated_at: datetime


class LearnerProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=128)
    background: str | None = Field(default=None, max_length=2000)
    programming_experience: str | None = Field(default=None, max_length=2000)
    technical_interests: str | None = Field(default=None, max_length=1000)
    learning_objectives: str | None = Field(default=None, max_length=2000)
    long_term_goals: str | None = Field(default=None, max_length=2000)
    preferred_teaching_approach: str | None = Field(default=None, max_length=256)
    current_engineering_level: str | None = Field(default=None, max_length=128)


class SkillOut(BaseModel):
    id: int
    slug: str
    name: str
    category: str
    proficiency_state: str
    confidence_level: float
    demonstrated_competencies: list[str]
    known_weaknesses: list[str]
    last_assessed_at: datetime | None = None
    successful_demonstrations: int
    failed_attempts: int
    revision_priority: int


class AssessmentEvidenceCreate(BaseModel):
    evidence_type: EvidenceType
    assistance_level: AssistanceLevel
    outcome: EvidenceOutcome
    summary: str = Field(..., min_length=3, max_length=1000)
    session_id: int | None = None
    task_id: int | None = None
    source: Literal["user_fact", "ai_observation", "verified_evidence"] = "verified_evidence"


class AssessmentEvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    skill_id: int
    session_id: int | None = None
    task_id: int | None = None
    evidence_type: str
    assistance_level: str
    outcome: str
    summary: str
    source: str
    created_at: datetime


class EpisodicMemoryOut(BaseModel):
    id: int
    session_id: int | None = None
    task_id: int | None = None
    domain: str
    event_type: str
    description: str
    outcome: str
    skill_refs: list[str]
    source: str
    is_corrected: bool
    created_at: datetime


class EpisodicMemoryUpdate(BaseModel):
    description: str | None = Field(default=None, min_length=3, max_length=1000)
    outcome: Literal["positive", "needs_work", "neutral"] | None = None
    domain: str | None = Field(default=None, min_length=1, max_length=64)


class SemanticMemoryOut(BaseModel):
    id: int
    domain: str
    statement: str
    confidence: float
    source: str
    supporting_event_ids: list[int]
    updated_at: datetime


class SemanticMemoryUpdate(BaseModel):
    statement: str = Field(..., min_length=3, max_length=1500)


class ActiveTaskOut(BaseModel):
    id: int
    title: str
    domain: str
    stage: str
    status: str
    completed_steps: list[str]
    outstanding_requirements: list[str]
    relevant_files: list[str]
    previous_attempts: list[str]
    mentor_feedback: str
    next_expected_action: str
    created_at: datetime
    updated_at: datetime


class ActiveTaskUpsert(BaseModel):
    title: str = Field(..., min_length=2, max_length=256)
    domain: str = Field(default="Python", min_length=1, max_length=64)
    stage: str = Field(default="LEVEL 1 — Investigation", max_length=64)
    completed_steps: list[str] = Field(default_factory=list)
    outstanding_requirements: list[str] = Field(default_factory=list)
    relevant_files: list[str] = Field(default_factory=list)
    previous_attempts: list[str] = Field(default_factory=list)
    mentor_feedback: str = Field(default="", max_length=2000)
    next_expected_action: str = Field(default="", max_length=1000)


class LearningSessionOut(BaseModel):
    id: int
    status: str
    started_at: datetime
    ended_at: datetime | None = None
    active_task_id: int | None = None
    active_task_title: str | None = None
    summary: str | None = None
    key_outcomes: list[str]
    unresolved_questions: list[str]
    next_action: str | None = None


class SessionStartResponse(BaseModel):
    session: LearningSessionOut
    greeting: str
    resumed_from_previous: bool


class SessionEndRequest(BaseModel):
    unresolved_questions: list[str] = Field(default_factory=list)
    next_action: str | None = Field(default=None, max_length=500)


class ContextDebugInfo(BaseModel):
    active_domain: str
    included_categories: list[str]
    historical_messages_included: int
    historical_messages_excluded: int
    episodic_memories_included: int
    episodic_memories_excluded: int
    excluded_domains: list[str]
    estimated_tokens: int
    assembled_context_preview: str


class MemoryAuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_type: str
    entity_id: int
    actor: str
    action: str
    field_name: str
    old_value: str | None = None
    new_value: str | None = None
    created_at: datetime


# --- AI Memory Proposal Schemas (validated by backend before persistence) ---

class ProposedEvent(BaseModel):
    domain: str = Field(..., min_length=1, max_length=64)
    event_type: str = Field(..., min_length=1, max_length=64)
    description: str = Field(..., min_length=3, max_length=500)
    outcome: Literal["positive", "needs_work", "neutral"] = "neutral"
    skill_refs: list[str] = Field(default_factory=list)


class ProposedSkillUpdate(BaseModel):
    skill_slug: str = Field(..., min_length=1, max_length=64)
    evidence_type: EvidenceType = "technical_reasoning"
    assistance_level: AssistanceLevel = "conceptual_hint"
    outcome: EvidenceOutcome = "partial"
    summary: str = Field(..., min_length=3, max_length=500)
    weakness_note: str | None = Field(default=None, max_length=256)
    competency_note: str | None = Field(default=None, max_length=256)


class ProposedSemanticUpdate(BaseModel):
    domain: str = Field(..., min_length=1, max_length=64)
    statement: str = Field(..., min_length=3, max_length=800)


class ProposedTaskProgress(BaseModel):
    stage: str | None = Field(default=None, max_length=64)
    completed_step: str | None = Field(default=None, max_length=256)
    mentor_feedback: str | None = Field(default=None, max_length=1000)
    next_expected_action: str | None = Field(default=None, max_length=500)


class MemoryProposal(BaseModel):
    """Structured memory updates proposed by Gemini, strictly validated by backend."""

    new_events: list[ProposedEvent] = Field(default_factory=list)
    skill_updates: list[ProposedSkillUpdate] = Field(default_factory=list)
    semantic_update: ProposedSemanticUpdate | None = None
    task_progress: ProposedTaskProgress | None = None
    profile_override_attempt: dict[str, str] | None = Field(
        default=None,
        description="If populated, backend rejects it because AI cannot overwrite user-provided profile facts.",
    )
