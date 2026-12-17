from __future__ import annotations

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


TaskStatus = Literal[
    "Available",
    "Assigned",
    "In Progress",
    "Under Review",
    "Changes Requested",
    "Completed",
    "Abandoned",
]

VerificationEvidenceType = Literal[
    "code_inspection",
    "test_execution",
    "runtime_verification",
    "learner_explanation",
]


class CurriculumTrackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str


class CurriculumTopicOut(BaseModel):
    id: int
    track_id: int
    track_code: str
    slug: str
    name: str
    skill_slug: str
    difficulty_level: int
    description: str
    prerequisites: list[str]
    prerequisites_met: bool
    missing_prerequisites: list[str]
    recommended_difficulty: int


class GeneratedTaskPayload(BaseModel):
    """Pydantic schema validating Gemini-generated engineering tickets."""

    title: str = Field(..., min_length=4, max_length=256)
    short_description: str = Field(..., min_length=10, max_length=1000)
    engineering_scenario: str = Field(..., min_length=10, max_length=3000)
    role_context: str = Field(default="Junior AI/ML Engineer", max_length=128)
    technical_domain: str = Field(..., min_length=2, max_length=64)
    difficulty: int = Field(..., ge=1, le=5)
    learning_objectives: list[str] = Field(..., min_length=1)
    prerequisites: list[str] = Field(default_factory=list)
    background_info: str = Field(default="", max_length=2000)
    required_investigation: list[str] = Field(default_factory=list)
    documentation_refs: list[str] = Field(default_factory=list)
    relevant_files: list[str] = Field(default_factory=list)
    implementation_requirements: list[str] = Field(..., min_length=1)
    constraints: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(..., min_length=1)
    expected_deliverables: list[str] = Field(..., min_length=1)
    verification_instructions: str = Field(..., min_length=5, max_length=1500)
    estimated_effort: str = Field(default="45-60 mins", max_length=64)
    assessment_rubric: list[str] = Field(default_factory=list)


class TaskGenerateRequest(BaseModel):
    topic_slug: str | None = Field(default=None, max_length=64)
    track_code: str | None = Field(default=None, max_length=8)
    allow_prerequisite_revision: bool = False


class TaskTransitionRequest(BaseModel):
    to_status: TaskStatus
    reason: str = Field(default="", max_length=500)


class TaskNotesUpdate(BaseModel):
    learner_notes: str = Field(..., max_length=8000)


class TaskHintRequest(BaseModel):
    hint_level: int | None = Field(default=None, ge=1, le=5)
    allow_full_solution: bool = False
    learner_question: str = Field(default="", max_length=1000)


class TaskHintOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    hint_level: int
    hint_text: str
    created_at: datetime


class TaskSubmissionCreate(BaseModel):
    submission_summary: str = Field(..., min_length=5, max_length=3000)
    code_or_diff: str = Field(default="", max_length=15000)
    verification_evidence_type: VerificationEvidenceType
    verification_output: str = Field(default="", max_length=8000)
    learner_explanation: str = Field(default="", max_length=4000)


class GeneratedReviewPayload(BaseModel):
    """Structured review output validated by backend."""

    overall_outcome: Literal["approved", "changes_requested", "needs_verification"]
    done_correctly: list[str] = Field(default_factory=list)
    problems_identified: list[str] = Field(default_factory=list)
    missing_requirements: list[str] = Field(default_factory=list)
    code_quality_notes: list[str] = Field(default_factory=list)
    improvement_suggestions: list[str] = Field(default_factory=list)
    understanding_questions: list[str] = Field(default_factory=list)
    recommended_next_action: str = Field(..., min_length=3, max_length=500)
    verified_requirements: list[str] = Field(default_factory=list)


class TaskReviewOut(BaseModel):
    id: int
    task_id: int
    submission_id: int
    overall_outcome: str
    done_correctly: list[str]
    problems_identified: list[str]
    missing_requirements: list[str]
    code_quality_notes: list[str]
    improvement_suggestions: list[str]
    understanding_questions: list[str]
    recommended_next_action: str
    created_at: datetime


class EngineeringTaskOut(BaseModel):
    id: int
    ticket_key: str
    title: str
    short_description: str
    engineering_scenario: str
    role_context: str
    technical_domain: str
    track_code: str
    topic_slug: str | None = None
    difficulty: int
    difficulty_label: str
    learning_objectives: list[str]
    prerequisites: list[str]
    background_info: str
    required_investigation: list[str]
    documentation_refs: list[str]
    relevant_files: list[str]
    implementation_requirements: list[str]
    constraints: list[str]
    acceptance_criteria: list[str]
    expected_deliverables: list[str]
    verification_instructions: str
    estimated_effort: str
    assessment_rubric: list[str]
    status: str
    current_stage: str
    verified_requirements: list[str]
    completion_percent: int
    learner_notes: str
    hints_used_count: int
    max_hint_level_used: int
    workflow_stage: str = "1_ticket_assignment"
    assignment_category: str = "debugging"
    starter_template_slug: str | None = None
    workspace_id: int | None = None
    workspace_path: str | None = None
    run_instructions: str = ""
    next_action: "NextActionOut | None" = None
    created_at: datetime
    updated_at: datetime


class NextActionOut(BaseModel):
    stage_number: int
    stage_key: str
    stage_title: str
    objective: str
    next_action: str
    cta_label: str
    cta_action: str
    target_file: str | None = None


class StartWorkingOut(BaseModel):
    task: EngineeringTaskOut
    workspace_id: int
    workspace_path: str
    vscode_opened: bool
    vscode_message: str


class RunTestsOut(BaseModel):
    test_run: "TaskTestRunOut"
    exit_code: int
    timed_out: bool = False


class InvestigationUpdateRequest(BaseModel):
    investigation_notes: str = Field(..., min_length=5, max_length=6000)


class TaskPlanSubmitRequest(BaseModel):
    investigation_notes: str = Field(default="", max_length=6000)
    problem_understanding: str = Field(..., min_length=5, max_length=3000)
    likely_cause: str = Field(..., min_length=3, max_length=2000)
    files_to_modify: list[str] = Field(default_factory=list)
    proposed_solution: str = Field(..., min_length=5, max_length=3000)
    potential_risks: str = Field(default="", max_length=2000)
    testing_plan: str = Field(..., min_length=3, max_length=2000)


class GeneratedPlanReviewPayload(BaseModel):
    approved: bool
    feedback: str = Field(..., min_length=3, max_length=1500)
    follow_up_questions: list[str] = Field(default_factory=list)


class TaskPlanOut(BaseModel):
    id: int
    task_id: int
    investigation_notes: str
    problem_understanding: str
    likely_cause: str
    files_to_modify: list[str]
    proposed_solution: str
    potential_risks: str
    testing_plan: str
    mentor_approved: bool
    mentor_feedback: str
    follow_up_questions: list[str]
    created_at: datetime


class TaskTestRunCreate(BaseModel):
    test_scope: str = Field(..., min_length=2, max_length=256)
    passed: bool
    output_summary: str = Field(..., min_length=3, max_length=6000)
    learner_explanation: str = Field(..., min_length=5, max_length=3000)


class TaskTestRunOut(BaseModel):
    id: int
    task_id: int
    test_scope: str
    passed: bool
    output_summary: str
    learner_explanation: str
    created_at: datetime


class GeneratedTeachBackQuestions(BaseModel):
    questions: list[str] = Field(..., min_length=1, max_length=5)


class TeachBackAnswerRequest(BaseModel):
    answers: list[str] = Field(..., min_length=1)


class GeneratedTeachBackEval(BaseModel):
    conceptual_score: int = Field(..., ge=0, le=100)
    accuracy_score: int = Field(..., ge=0, le=100)
    reasoning_score: int = Field(..., ge=0, le=100)
    passed: bool
    mentor_feedback: str = Field(..., min_length=3, max_length=1500)


class TaskTeachBackOut(BaseModel):
    id: int
    task_id: int
    questions: list[str]
    learner_answers: list[str]
    conceptual_score: int
    accuracy_score: int
    reasoning_score: int
    passed: bool
    mentor_feedback: str
    created_at: datetime


class TaskDetailOut(BaseModel):
    task: EngineeringTaskOut
    hints: list[TaskHintOut]
    reviews: list[TaskReviewOut]
    plans: list[TaskPlanOut] = Field(default_factory=list)
    test_runs: list[TaskTestRunOut] = Field(default_factory=list)
    teach_backs: list[TaskTeachBackOut] = Field(default_factory=list)
