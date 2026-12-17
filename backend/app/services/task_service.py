from __future__ import annotations

import json
import logging
import subprocess
import sys
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.memory import Skill
from app.models.mentor import TokenUsageLog
from app.models.tasks import (
    CurriculumTopic,
    CurriculumTrack,
    EngineeringTask,
    TaskHintLog,
    TaskPlan,
    TaskReview,
    TaskStateTransition,
    TaskSubmission,
    TaskTeachBack,
    TaskTestRun,
    TopicPrerequisite,
)
from app.prompts.task_prompts import (
    TASK_GENERATION_SYSTEM_PROMPT,
    TASK_HINT_SYSTEM_PROMPT,
    TASK_REVIEW_SYSTEM_PROMPT,
)
from app.schemas.memory import ActiveTaskUpsert, AssessmentEvidenceCreate
from app.schemas.tasks import (
    CurriculumTopicOut,
    CurriculumTrackOut,
    EngineeringTaskOut,
    GeneratedPlanReviewPayload,
    GeneratedReviewPayload,
    GeneratedTaskPayload,
    GeneratedTeachBackEval,
    GeneratedTeachBackQuestions,
    NextActionOut,
    RunTestsOut,
    StartWorkingOut,
    TaskDetailOut,
    TaskGenerateRequest,
    TaskHintOut,
    TaskHintRequest,
    TaskPlanOut,
    TaskPlanSubmitRequest,
    TaskReviewOut,
    TaskSubmissionCreate,
    TaskTeachBackOut,
    TaskTestRunCreate,
    TaskTestRunOut,
    TeachBackAnswerRequest,
)
from app.services.gemini_service import GeminiService, GeminiServiceError
from app.services.memory_service import MemoryService
from app.services.repo_service import RepoService
from app.services.starter_repo_service import StarterRepoService
from app.services.vscode_service import open_workspace_in_vscode
from app.starter_templates import select_template_for_task

logger = logging.getLogger(__name__)

DIFFICULTY_LABELS: dict[int, str] = {
    1: "Level 1 — Guided",
    2: "Level 2 — Supported",
    3: "Level 3 — Independent",
    4: "Level 4 — Advanced",
    5: "Level 5 — Professional Simulation",
}

ACTIVE_TASK_STATUSES = {"Assigned", "In Progress", "Under Review", "Changes Requested"}

VALID_TRANSITIONS: dict[str, set[str]] = {
    "Available": {"Assigned", "Abandoned"},
    "Assigned": {"In Progress", "Abandoned"},
    "In Progress": {"Under Review", "Abandoned"},
    "Under Review": {"Completed", "Changes Requested"},
    "Changes Requested": {"In Progress", "Under Review", "Abandoned"},
    "Completed": set(),
    "Abandoned": set(),
}

TRACKS_SEED: list[tuple[str, str, str]] = [
    ("A", "Programming Foundations", "Python, OOP, testing, debugging, and software craftsmanship."),
    ("B", "Data Structures and Algorithms", "Core data structures, searching, sorting, and complexity."),
    ("C", "Mathematics for Machine Learning", "Linear algebra, calculus, gradients, probability, and inference."),
    ("D", "Data Science and Data Engineering", "NumPy, Pandas, SQL, ETL pipelines, and data quality."),
    ("E", "Classical Machine Learning", "Supervised/unsupervised learning, validation, and tuning."),
    ("F", "Deep Learning", "Neural networks, backpropagation, CNNs, RNNs, Transformers, PyTorch."),
    ("G", "Applied AI Engineering", "Hugging Face, LLM APIs, RAG, quantization, FastAPI, MLOps."),
    ("H", "Research Engineering", "Paper reading, experiment design, ablations, and reproducibility."),
]

# (track_code, slug, name, skill_slug, difficulty_level, description)
TOPICS_SEED: list[tuple[str, str, str, str, int, str]] = [
    ("A", "python_fundamentals", "Python Fundamentals & Testing", "python", 1, "Functions, exceptions, file I/O, typing, and pytest."),
    ("A", "oop_design", "Object-Oriented Design", "oop", 2, "Clean classes, composition, and maintainable abstractions."),
    ("B", "data_structures", "Core Data Structures", "dsa", 2, "Hash maps, stacks, queues, trees, and graphs."),
    ("B", "algorithms_complexity", "Algorithms & Complexity", "dsa", 3, "Binary search, sorting, recursion, and Big-O analysis."),
    ("C", "linear_algebra", "Linear Algebra & Matrix Ops", "math_ml", 2, "Matrix multiplication, eigenvalues, and vector spaces."),
    ("C", "probability_basics", "Probability & Bayes' Theorem", "prob_stats", 2, "Distributions, conditional probability, and Bayes' theorem."),
    ("C", "statistical_inference", "Statistical Inference", "prob_stats", 3, "Hypothesis testing, confidence intervals, and significance."),
    ("D", "numpy_arrays", "NumPy & Vectorization", "numpy", 2, "Broadcasting, slicing, and vectorized array computation."),
    ("D", "pandas_etl", "Pandas & Data Cleaning", "pandas", 2, "Missing-value handling, joins, and ETL pipelines."),
    ("D", "sql_analytics", "SQL & Relational Queries", "sql", 2, "Joins, aggregations, window functions, and indexing."),
    ("E", "classical_ml_models", "Classical ML & Validation", "classical_ml", 3, "Cross-validation, data leakage, and bias-variance."),
    ("E", "model_evaluation", "Model Evaluation & Tuning", "classical_ml", 3, "Metrics, hyperparameter tuning, and error analysis."),
    ("F", "tensor_operations", "Tensor Operations & Broadcasting", "pytorch", 2, "Tensor shapes, views, broadcasting, and device placement."),
    ("F", "pytorch_basics", "PyTorch Training Loops", "pytorch", 3, "Dataset, DataLoader, autograd, loss, and optimizer steps."),
    ("F", "neural_networks", "Neural Networks & Regularization", "deep_learning", 3, "Backprop, BatchNorm, Dropout, and optimizers."),
    ("F", "training_optimization", "Deep Learning Optimization", "deep_learning", 4, "Gradient clipping, LR schedules, and convergence debugging."),
    ("F", "transformers_attention", "Attention & Transformers", "transformers", 4, "Self-attention, positional encoding, and transformer blocks."),
    ("G", "llm_rag_systems", "LLM Engineering & RAG", "rag", 4, "Embeddings, retrieval, chunking, and evaluation pipelines."),
    ("G", "inference_optimization", "Inference Latency & Serving", "model_optimization", 4, "Profiling, batching, quantization, and FastAPI serving."),
    ("H", "experiment_design", "Experiment Design & Ablations", "math_ml", 4, "Controlled baselines, seeds, and ablation studies."),
    ("H", "research_reproduction", "Research Paper Reproduction", "deep_learning", 5, "Translating paper math into reproducible experiments."),
]

PREREQUISITES_SEED: list[tuple[str, str]] = [
    ("oop_design", "python_fundamentals"),
    ("data_structures", "python_fundamentals"),
    ("algorithms_complexity", "data_structures"),
    ("numpy_arrays", "python_fundamentals"),
    ("pandas_etl", "numpy_arrays"),
    ("classical_ml_models", "pandas_etl"),
    ("model_evaluation", "classical_ml_models"),
    ("tensor_operations", "numpy_arrays"),
    ("pytorch_basics", "tensor_operations"),
    ("neural_networks", "pytorch_basics"),
    ("training_optimization", "neural_networks"),
    ("transformers_attention", "neural_networks"),
    ("llm_rag_systems", "pytorch_basics"),
    ("inference_optimization", "pytorch_basics"),
    ("statistical_inference", "probability_basics"),
    ("model_evaluation", "statistical_inference"),
    ("experiment_design", "model_evaluation"),
    ("research_reproduction", "experiment_design"),
]


def _loads_list(raw: str) -> list[str]:
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except json.JSONDecodeError:
        return []


def _dumps_list(items: list[str]) -> str:
    return json.dumps(items, ensure_ascii=False)


def seed_curriculum(db: Session) -> None:
    """Idempotently seed Tracks A-H, curriculum topics, prerequisite edges, and starter tickets."""
    existing_tracks = {t.code: t for t in db.scalars(select(CurriculumTrack)).all()}
    for code, name, desc in TRACKS_SEED:
        if code not in existing_tracks:
            t = CurriculumTrack(code=code, name=name, description=desc)
            db.add(t)
            db.flush()
            existing_tracks[code] = t

    existing_topics = {t.slug: t for t in db.scalars(select(CurriculumTopic)).all()}
    for track_code, slug, name, skill_slug, diff, desc in TOPICS_SEED:
        if slug not in existing_topics:
            topic = CurriculumTopic(
                track_id=existing_tracks[track_code].id,
                slug=slug,
                name=name,
                skill_slug=skill_slug,
                difficulty_level=diff,
                description=desc,
            )
            db.add(topic)
            db.flush()
            existing_topics[slug] = topic

    existing_edges = {
        (e.topic_id, e.prerequisite_topic_id)
        for e in db.scalars(select(TopicPrerequisite)).all()
    }
    for topic_slug, prereq_slug in PREREQUISITES_SEED:
        if topic_slug in existing_topics and prereq_slug in existing_topics:
            pair = (existing_topics[topic_slug].id, existing_topics[prereq_slug].id)
            if pair not in existing_edges:
                db.add(TopicPrerequisite(topic_id=pair[0], prerequisite_topic_id=pair[1]))
                existing_edges.add(pair)

    # Seed two starter realistic tickets if no tasks exist yet
    if db.scalar(select(EngineeringTask.id).limit(1)) is None:
        starter_tasks = [
            EngineeringTask(
                ticket_key="FORGE-101",
                title="Investigate and fix inconsistent missing-value handling",
                short_description="Standardize NaN imputation across numeric and categorical columns in the ETL pipeline.",
                engineering_scenario=(
                    "A data preprocessing pipeline is producing inconsistent training/serving features "
                    "because numeric columns are mean-imputed in one module and zero-filled in another."
                ),
                role_context="Junior Data & ML Engineer — Feature Pipeline Team",
                technical_domain="Pandas",
                track_code="D",
                topic_slug="pandas_etl",
                difficulty=1,
                learning_objectives_json=_dumps_list([
                    "Audit existing missing-value handling across pipeline stages",
                    "Prevent train/test leakage when computing imputation statistics",
                    "Write deterministic unit tests for edge cases (all-NaN columns)",
                ]),
                prerequisites_json=_dumps_list(["numpy_arrays"]),
                background_info="Inconsistent imputation shifts feature distributions between training and inference.",
                required_investigation_json=_dumps_list([
                    "Locate all fillna() / SimpleImputer calls",
                    "Identify which columns are numeric vs categorical",
                ]),
                documentation_refs_json=_dumps_list(["scikit-learn SimpleImputer docs", "Pandas missing data guide"]),
                relevant_files_json=_dumps_list(["etl/imputer.py", "etl/schema.py", "tests/test_imputer.py"]),
                implementation_requirements_json=_dumps_list([
                    "Fit imputer on training split only",
                    "Support mean and median strategies for numeric columns",
                ]),
                constraints_json=_dumps_list(["Do not mutate input records in place"]),
                acceptance_criteria_json=_dumps_list([
                    "Missing values are handled consistently across train and inference",
                    "Unit tests cover mean, median, and transform-before-fit edge cases",
                ]),
                expected_deliverables_json=_dumps_list(["Updated TabularImputer class", "Pytest edge-case tests"]),
                verification_instructions="Run pytest -v in the assignment workspace.",
                estimated_effort="45 mins",
                assessment_rubric_json=_dumps_list(["Correctness", "Leakage prevention", "Edge-case testing"]),
                status="Available",
                assignment_category="feature_implementation",
                starter_template_slug="missing_value_imputer",
                run_instructions="pytest -v",
            ),
            EngineeringTask(
                ticket_key="FORGE-102",
                title="Diagnose incorrect tensor dimensions in PyTorch training loop",
                short_description="Trace and fix a shape mismatch between DataLoader batches and the linear classifier.",
                engineering_scenario=(
                    "A PyTorch training script crashes on the first forward pass with a RuntimeError "
                    "about mat1 and mat2 shapes not being multiplicable."
                ),
                role_context="Junior Deep Learning Engineer — Vision Modeling Team",
                technical_domain="PyTorch",
                track_code="F",
                topic_slug="tensor_operations",
                difficulty=2,
                learning_objectives_json=_dumps_list([
                    "Trace tensor shapes from Dataset -> DataLoader -> Model.forward",
                    "Distinguish batch dimension from feature/channel dimensions",
                ]),
                prerequisites_json=_dumps_list(["numpy_arrays"]),
                background_info="Shape mismatches often stem from missing flatten/reshape or wrong channel ordering.",
                required_investigation_json=_dumps_list([
                    "Print batch tensor shapes before and inside forward()",
                    "Verify in_features of nn.Linear matches flattened tensor size",
                ]),
                documentation_refs_json=_dumps_list(["PyTorch Tensor.reshape vs view", "nn.Linear documentation"]),
                relevant_files_json=_dumps_list(["trainer/loop.py", "tests/test_trainer.py"]),
                implementation_requirements_json=_dumps_list([
                    "Clear accumulated gradients before each backward pass",
                    "Use eval() mode during evaluation",
                ]),
                constraints_json=_dumps_list(["Preserve existing function signatures"]),
                acceptance_criteria_json=_dumps_list([
                    "Gradients are zeroed before each optimizer step",
                    "Model runs in eval mode during validation",
                ]),
                expected_deliverables_json=_dumps_list(["Fixed training & eval loop", "Pytest verification output"]),
                verification_instructions="Run pytest -v in the assignment workspace.",
                estimated_effort="45 mins",
                assessment_rubric_json=_dumps_list(["Gradient hygiene", "Eval mode", "Verification"]),
                status="Available",
                assignment_category="deep_learning",
                starter_template_slug="pytorch_training_bug",
                run_instructions="pytest -v",
            ),
        ]
        db.add_all(starter_tasks)

    db.commit()


class TaskWorkflowError(ValueError):
    """Raised when a task state transition, prerequisite, or validation rule is violated."""


class TaskService:
    """Manages curriculum, adaptive difficulty, task generation, lifecycle, hints, and reviews."""

    def __init__(
        self,
        settings: Settings,
        gemini_service: GeminiService,
        memory_service: MemoryService | None = None,
    ) -> None:
        self._settings = settings
        self._gemini = gemini_service
        self._memory = memory_service or MemoryService()

    def _derive_next_action(self, task: EngineeringTask, db: Session | None = None) -> NextActionOut:
        """Deterministically derive the next recommended action from real task state."""
        relevant = _loads_list(task.relevant_files_json)
        first_file = relevant[0] if relevant else "README.md"

        if task.status == "Completed":
            return NextActionOut(
                stage_number=7,
                stage_key="completed",
                stage_title="Assignment Complete",
                objective="All implementation, testing, review, and teach-back criteria verified.",
                next_action="Request your next engineering assignment when ready.",
                cta_label="Next Assignment",
                cta_action="next_task",
            )

        if task.status == "Abandoned":
            return NextActionOut(
                stage_number=1,
                stage_key="assignment",
                stage_title="Assignment Closed",
                objective="This ticket was abandoned.",
                next_action="Generate or select another engineering ticket.",
                cta_label="View Tasks",
                cta_action="next_task",
            )

        if task.status == "Available" or task.workspace_id is None:
            return NextActionOut(
                stage_number=1,
                stage_key="assignment",
                stage_title="1. Assignment",
                objective="Read the engineering ticket and prepare your local workspace.",
                next_action="Click Start Working to create your starter codebase and open it in VS Code.",
                cta_label="Start Working",
                cta_action="start_working",
                target_file=first_file,
            )

        latest_plan = (
            db.scalar(
                select(TaskPlan).where(TaskPlan.task_id == task.id).order_by(TaskPlan.id.desc()).limit(1)
            )
            if db is not None
            else None
        )
        latest_test = (
            db.scalar(
                select(TaskTestRun).where(TaskTestRun.task_id == task.id).order_by(TaskTestRun.id.desc()).limit(1)
            )
            if db is not None
            else None
        )
        latest_review = (
            db.scalar(
                select(TaskReview).where(TaskReview.task_id == task.id).order_by(TaskReview.id.desc()).limit(1)
            )
            if db is not None
            else None
        )
        latest_tb = (
            db.scalar(
                select(TaskTeachBack)
                .where(TaskTeachBack.task_id == task.id)
                .order_by(TaskTeachBack.id.desc())
                .limit(1)
            )
            if db is not None
            else None
        )

        if task.status == "Changes Requested" or (
            latest_review is not None and latest_review.overall_outcome == "changes_requested"
        ):
            return NextActionOut(
                stage_number=6,
                stage_key="review",
                stage_title="6. Review & Revision",
                objective="Address senior engineer review comments and verify fixes.",
                next_action="Update your code based on review feedback, re-run tests, and resubmit.",
                cta_label="Submit Revision",
                cta_action="submit_review",
                target_file=first_file,
            )

        if latest_review is not None and latest_review.overall_outcome == "approved":
            if latest_tb is not None and bool(latest_tb.passed):
                return NextActionOut(
                    stage_number=7,
                    stage_key="teach_back",
                    stage_title="7. Teach-back Passed",
                    objective="Your implementation and explanation are both approved.",
                    next_action="Mark the assignment Completed to record your skill progress.",
                    cta_label="Complete Assignment",
                    cta_action="complete_task",
                )
            return NextActionOut(
                stage_number=7,
                stage_key="teach_back",
                stage_title="7. Teach-back",
                objective="Demonstrate your understanding of the fix and trade-offs.",
                next_action="Answer the mentor's teach-back questions to verify conceptual mastery.",
                cta_label="Start Teach-back",
                cta_action="teach_back",
            )

        if not task.learner_notes.strip() and latest_plan is None:
            return NextActionOut(
                stage_number=2,
                stage_key="investigation",
                stage_title="2. Investigation",
                objective="Understand the existing codebase and locate the root cause.",
                next_action=f"Open {first_file} in the editor or VS Code and record your investigation notes.",
                cta_label=f"Inspect {first_file}",
                cta_action="open_file",
                target_file=first_file,
            )

        if latest_plan is None or not bool(latest_plan.mentor_approved):
            return NextActionOut(
                stage_number=3,
                stage_key="planning",
                stage_title="3. Planning",
                objective="Explain how you intend to solve the problem before editing.",
                next_action="Submit your implementation plan for mentor review.",
                cta_label="Submit Plan",
                cta_action="submit_plan",
                target_file=first_file,
            )

        if latest_test is None:
            return NextActionOut(
                stage_number=4,
                stage_key="implementation",
                stage_title="4. Implementation",
                objective="Implement your fix cleanly in the starter repository.",
                next_action="Edit the relevant files in VS Code or the built-in editor, then run tests.",
                cta_label="Run Tests",
                cta_action="run_tests",
                target_file=first_file,
            )

        if not bool(latest_test.passed):
            return NextActionOut(
                stage_number=5,
                stage_key="testing",
                stage_title="5. Testing",
                objective="Verify your changes against the test suite.",
                next_action="Tests failed — inspect the failure output, refine your code, and re-run tests.",
                cta_label="Re-run Tests",
                cta_action="run_tests",
                target_file=first_file,
            )

        return NextActionOut(
            stage_number=6,
            stage_key="review",
            stage_title="6. Code Review",
            objective="Submit your tested implementation for senior engineer review.",
            next_action="Tests are passing! Submit your diff and explanation for code review.",
            cta_label="Submit for Review",
            cta_action="submit_review",
            target_file=first_file,
        )

    def _to_out(self, task: EngineeringTask, db: Session | None = None) -> EngineeringTaskOut:
        criteria = _loads_list(task.acceptance_criteria_json)
        verified = _loads_list(task.verified_requirements_json)
        pct = int(round((len(verified) / len(criteria)) * 100)) if criteria else (100 if task.status == "Completed" else 0)
        return EngineeringTaskOut(
            id=task.id,
            ticket_key=task.ticket_key,
            title=task.title,
            short_description=task.short_description,
            engineering_scenario=task.engineering_scenario,
            role_context=task.role_context,
            technical_domain=task.technical_domain,
            track_code=task.track_code,
            topic_slug=task.topic_slug,
            difficulty=task.difficulty,
            difficulty_label=DIFFICULTY_LABELS.get(task.difficulty, f"Level {task.difficulty}"),
            learning_objectives=_loads_list(task.learning_objectives_json),
            prerequisites=_loads_list(task.prerequisites_json),
            background_info=task.background_info,
            required_investigation=_loads_list(task.required_investigation_json),
            documentation_refs=_loads_list(task.documentation_refs_json),
            relevant_files=_loads_list(task.relevant_files_json),
            implementation_requirements=_loads_list(task.implementation_requirements_json),
            constraints=_loads_list(task.constraints_json),
            acceptance_criteria=criteria,
            expected_deliverables=_loads_list(task.expected_deliverables_json),
            verification_instructions=task.verification_instructions,
            estimated_effort=task.estimated_effort,
            assessment_rubric=_loads_list(task.assessment_rubric_json),
            status=task.status,
            current_stage=task.current_stage,
            verified_requirements=verified,
            completion_percent=min(100, pct),
            learner_notes=task.learner_notes,
            hints_used_count=task.hints_used_count,
            max_hint_level_used=task.max_hint_level_used,
            workflow_stage=task.workflow_stage,
            assignment_category=task.assignment_category,
            starter_template_slug=task.starter_template_slug,
            workspace_id=task.workspace_id,
            workspace_path=task.workspace_path,
            run_instructions=task.run_instructions,
            next_action=self._derive_next_action(task, db=db),
            created_at=task.created_at,
            updated_at=task.updated_at,
        )

    def _to_review_out(self, row: TaskReview) -> TaskReviewOut:
        return TaskReviewOut(
            id=row.id,
            task_id=row.task_id,
            submission_id=row.submission_id,
            overall_outcome=row.overall_outcome,
            done_correctly=_loads_list(row.done_correctly_json),
            problems_identified=_loads_list(row.problems_identified_json),
            missing_requirements=_loads_list(row.missing_requirements_json),
            code_quality_notes=_loads_list(row.code_quality_notes_json),
            improvement_suggestions=_loads_list(row.improvement_suggestions_json),
            understanding_questions=_loads_list(row.understanding_questions_json),
            recommended_next_action=row.recommended_next_action,
            created_at=row.created_at,
        )

    # --- Curriculum & Adaptive Difficulty ---

    def list_tracks(self, db: Session) -> list[CurriculumTrackOut]:
        tracks = list(db.scalars(select(CurriculumTrack).order_by(CurriculumTrack.code)).all())
        return [CurriculumTrackOut.model_validate(t) for t in tracks]

    def compute_recommended_difficulty(self, db: Session, skill_slug: str) -> int:
        skill = db.scalar(select(Skill).where(Skill.slug == skill_slug))
        if skill is None:
            return 1
        state = skill.proficiency_state
        if skill.failed_attempts > skill.successful_demonstrations:
            return 1
        mapping = {
            "Not introduced": 1,
            "Introduced": 1,
            "Practising": 2,
            "Developing": 3,
            "Competent": 4,
            "Proficient": 5,
        }
        return mapping.get(state, 1)

    def _topic_satisfied(self, db: Session, topic: CurriculumTopic) -> bool:
        skill = db.scalar(select(Skill).where(Skill.slug == topic.skill_slug))
        if skill and skill.proficiency_state in ("Practising", "Developing", "Competent", "Proficient"):
            return True
        completed_task = db.scalar(
            select(EngineeringTask.id)
            .where(EngineeringTask.topic_slug == topic.slug, EngineeringTask.status == "Completed")
            .limit(1)
        )
        return completed_task is not None

    def list_topics(self, db: Session, track_code: str | None = None) -> list[CurriculumTopicOut]:
        tracks_by_id = {t.id: t for t in db.scalars(select(CurriculumTrack)).all()}
        all_topics = list(db.scalars(select(CurriculumTopic).order_by(CurriculumTopic.id)).all())
        topics_by_id = {t.id: t for t in all_topics}
        edges = list(db.scalars(select(TopicPrerequisite)).all())

        prereqs_map: dict[int, list[CurriculumTopic]] = {}
        for edge in edges:
            if edge.prerequisite_topic_id in topics_by_id:
                prereqs_map.setdefault(edge.topic_id, []).append(topics_by_id[edge.prerequisite_topic_id])

        result: list[CurriculumTopicOut] = []
        for topic in all_topics:
            t_code = tracks_by_id[topic.track_id].code
            if track_code and t_code != track_code.upper():
                continue
            prereqs = prereqs_map.get(topic.id, [])
            missing = [p.slug for p in prereqs if not self._topic_satisfied(db, p)]
            result.append(
                CurriculumTopicOut(
                    id=topic.id,
                    track_id=topic.track_id,
                    track_code=t_code,
                    slug=topic.slug,
                    name=topic.name,
                    skill_slug=topic.skill_slug,
                    difficulty_level=topic.difficulty_level,
                    description=topic.description,
                    prerequisites=[p.slug for p in prereqs],
                    prerequisites_met=len(missing) == 0,
                    missing_prerequisites=missing,
                    recommended_difficulty=self.compute_recommended_difficulty(db, topic.skill_slug),
                )
            )
        return result

    # --- Task Generation ---

    def _next_ticket_key(self, db: Session) -> str:
        count = len(list(db.scalars(select(EngineeringTask.id)).all()))
        return f"FORGE-{101 + count}"

    def generate_task(self, db: Session, req: TaskGenerateRequest) -> EngineeringTaskOut:
        topics = self.list_topics(db, track_code=req.track_code)
        if not topics:
            raise TaskWorkflowError("No curriculum topics available for the requested filter.")

        chosen: CurriculumTopicOut | None = None
        if req.topic_slug:
            chosen = next((t for t in topics if t.slug == req.topic_slug), None)
            if chosen is None:
                raise TaskWorkflowError(f"Unknown topic slug: {req.topic_slug}")
            if not chosen.prerequisites_met and not req.allow_prerequisite_revision:
                raise TaskWorkflowError(
                    f"Missing prerequisites for '{chosen.name}': {', '.join(chosen.missing_prerequisites)}"
                )
        else:
            # Prefer topics with met prerequisites and weak/unintroduced skills
            eligible = [t for t in topics if t.prerequisites_met] or topics
            chosen = eligible[0]

        difficulty = chosen.recommended_difficulty
        skill = db.scalar(select(Skill).where(Skill.slug == chosen.skill_slug))
        profile = self._memory.get_profile(db)

        if self._settings.is_gemini_configured:
            compact_prompt = (
                f"Generate a realistic engineering ticket.\n"
                f"Topic: {chosen.name} ({chosen.slug}) | Track: {chosen.track_code} | "
                f"Difficulty: {difficulty} ({DIFFICULTY_LABELS[difficulty]})\n"
                f"Skill State: {skill.proficiency_state if skill else 'Not introduced'}\n"
                f"Weaknesses: {skill.known_weaknesses_json if skill else '[]'}\n"
                f"Prerequisites: {', '.join(chosen.prerequisites) or 'None'}\n"
                f"Learner Objectives: {profile.learning_objectives[:200] or 'Build practical AI/ML engineering skills'}"
            )
            payload, p_tok, c_tok, t_tok, model_name = self._gemini.generate_structured_json(
                system_prompt=TASK_GENERATION_SYSTEM_PROMPT,
                user_prompt=compact_prompt,
                schema_cls=GeneratedTaskPayload,
                temperature=0.4,
            )
            db.add(
                TokenUsageLog(
                    model_name=model_name,
                    operation="task_generation",
                    prompt_tokens=p_tok,
                    completion_tokens=c_tok,
                    total_tokens=t_tok,
                    success=True,
                )
            )
        else:
            # Deterministic curated fallback when offline / unconfigured
            payload = GeneratedTaskPayload(
                title=f"[{chosen.name}] Investigate and resolve pipeline reliability issue",
                short_description=f"Hands-on engineering ticket for {chosen.name} ({DIFFICULTY_LABELS[difficulty]}).",
                engineering_scenario=(
                    f"Your team's {chosen.name} module is exhibiting subtle edge-case failures in staging. "
                    f"Investigate the root cause, implement a clean fix, and verify with tests."
                ),
                role_context="Junior AI/ML Engineer",
                technical_domain=skill.name if skill else chosen.name,
                difficulty=difficulty,
                learning_objectives=[f"Apply {chosen.name} concepts in a production-style debugging workflow"],
                prerequisites=chosen.prerequisites,
                background_info=chosen.description,
                required_investigation=["Inspect module entrypoints", "Reproduce failure with minimal input"],
                documentation_refs=[f"{chosen.name} official documentation"],
                relevant_files=["src/pipeline.py", "tests/test_pipeline.py"],
                implementation_requirements=["Implement minimal, well-typed fix", "Handle boundary inputs"],
                constraints=["Preserve existing public function signatures"],
                acceptance_criteria=[
                    "Root cause is clearly explained",
                    "Implementation passes unit tests for normal and edge cases",
                ],
                expected_deliverables=["Code fix", "Test output", "Brief explanation of trade-offs"],
                verification_instructions="Run pytest and include the observed output in your submission.",
                estimated_effort="45-60 mins",
                assessment_rubric=["Correctness", "Edge-case handling", "Technical explanation"],
            )

        matched_tpl = select_template_for_task(
            topic_slug=chosen.slug,
            technical_domain=payload.technical_domain,
        )

        task = EngineeringTask(
            ticket_key=self._next_ticket_key(db),
            title=payload.title,
            short_description=payload.short_description,
            engineering_scenario=payload.engineering_scenario,
            role_context=payload.role_context,
            technical_domain=payload.technical_domain,
            track_code=chosen.track_code,
            topic_slug=chosen.slug,
            difficulty=payload.difficulty,
            learning_objectives_json=_dumps_list(payload.learning_objectives),
            prerequisites_json=_dumps_list(payload.prerequisites),
            background_info=payload.background_info,
            required_investigation_json=_dumps_list(payload.required_investigation),
            documentation_refs_json=_dumps_list(payload.documentation_refs),
            relevant_files_json=_dumps_list(
                payload.relevant_files if self._settings.is_gemini_configured else list(matched_tpl.relevant_files)
            ),
            implementation_requirements_json=_dumps_list(payload.implementation_requirements),
            constraints_json=_dumps_list(payload.constraints),
            acceptance_criteria_json=_dumps_list(payload.acceptance_criteria),
            expected_deliverables_json=_dumps_list(payload.expected_deliverables),
            verification_instructions=payload.verification_instructions,
            estimated_effort=payload.estimated_effort,
            assessment_rubric_json=_dumps_list(payload.assessment_rubric),
            status="Available",
            assignment_category=matched_tpl.category,
            starter_template_slug=matched_tpl.slug,
            run_instructions=matched_tpl.run_instructions,
        )
        db.add(task)
        db.commit()
        db.refresh(task)

        # Prepare starter repository immediately so the ticket is ready to work on
        starter_svc = StarterRepoService(self._settings, RepoService())
        starter_svc.ensure_assignment_workspace(db, task)
        return self._to_out(task, db=db)

    # --- Task Queries & Lifecycle ---

    def list_tasks(
        self,
        db: Session,
        status: str | None = None,
        domain: str | None = None,
        difficulty: int | None = None,
    ) -> list[EngineeringTaskOut]:
        stmt = select(EngineeringTask).order_by(EngineeringTask.id.desc())
        if status:
            stmt = stmt.where(EngineeringTask.status == status)
        if domain:
            stmt = stmt.where(EngineeringTask.technical_domain == domain)
        if difficulty:
            stmt = stmt.where(EngineeringTask.difficulty == difficulty)
        rows = list(db.scalars(stmt).all())
        return [self._to_out(r, db=db) for r in rows]

    def get_task_detail(self, db: Session, task_id: int) -> TaskDetailOut:
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")
        hints = list(
            db.scalars(
                select(TaskHintLog).where(TaskHintLog.task_id == task_id).order_by(TaskHintLog.id.asc())
            ).all()
        )
        reviews = list(
            db.scalars(
                select(TaskReview).where(TaskReview.task_id == task_id).order_by(TaskReview.id.desc())
            ).all()
        )
        plans = list(
            db.scalars(
                select(TaskPlan).where(TaskPlan.task_id == task_id).order_by(TaskPlan.id.desc())
            ).all()
        )
        test_runs = list(
            db.scalars(
                select(TaskTestRun).where(TaskTestRun.task_id == task_id).order_by(TaskTestRun.id.desc())
            ).all()
        )
        teach_backs = list(
            db.scalars(
                select(TaskTeachBack).where(TaskTeachBack.task_id == task_id).order_by(TaskTeachBack.id.desc())
            ).all()
        )
        return TaskDetailOut(
            task=self._to_out(task, db=db),
            hints=[TaskHintOut.model_validate(h) for h in hints],
            reviews=[self._to_review_out(r) for r in reviews],
            plans=[self._to_plan_out(p) for p in plans],
            test_runs=[self._to_test_run_out(tr) for tr in test_runs],
            teach_backs=[self._to_teach_back_out(tb) for tb in teach_backs],
        )

    def start_working(
        self,
        db: Session,
        task_id: int,
        *,
        open_vscode: bool = True,
    ) -> StartWorkingOut:
        """Ensure starter workspace exists, activate the task, and optionally open VS Code."""
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")
        if task.status in {"Completed", "Abandoned"}:
            raise TaskWorkflowError(f"Cannot start working on a {task.status} task.")

        if task.status == "Available":
            self.transition_task(db, task_id, "Assigned", reason="Learner started working")
            self.transition_task(db, task_id, "In Progress", reason="Workspace opened")
        elif task.status == "Assigned":
            self.transition_task(db, task_id, "In Progress", reason="Workspace opened")

        db.refresh(task)
        starter_svc = StarterRepoService(self._settings, RepoService())
        ws = starter_svc.ensure_assignment_workspace(db, task)

        vscode_opened = False
        vscode_message = "VS Code launch skipped."
        if open_vscode:
            res = open_workspace_in_vscode(db, self._settings, ws.root_path)
            vscode_opened = res.opened
            vscode_message = res.message

        return StartWorkingOut(
            task=self._to_out(task, db=db),
            workspace_id=ws.id,
            workspace_path=ws.root_path,
            vscode_opened=vscode_opened,
            vscode_message=vscode_message,
        )

    def run_workspace_tests(self, db: Session, task_id: int) -> RunTestsOut:
        """Explicitly run pytest inside the task's registered assignment workspace."""
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")
        if not task.workspace_path:
            raise TaskWorkflowError("Task has no starter workspace yet. Click Start Working first.")

        ws_dir = Path(task.workspace_path).resolve()
        assignments_root = (Path(self._settings.forge_workspace_dir).resolve() / "assignments").resolve()
        if not ws_dir.exists() or not ws_dir.is_dir():
            raise TaskWorkflowError("Assignment workspace directory does not exist on disk.")
        if not ws_dir.is_relative_to(assignments_root):
            raise TaskWorkflowError("Refusing to execute tests outside FORGE_WORKSPACE/assignments.")

        timed_out = False
        exit_code = 1
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-v"],
                cwd=str(ws_dir),
                capture_output=True,
                text=True,
                shell=False,
                timeout=self._settings.test_execution_timeout_seconds,
            )
            exit_code = proc.returncode
            combined = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            combined = f"Test execution timed out after {self._settings.test_execution_timeout_seconds}s.\n{exc.stdout or ''}"

        output_summary = combined.strip()[:8000] or "(no output)"
        passed = exit_code == 0 and not timed_out

        row = TaskTestRun(
            task_id=task.id,
            test_scope="pytest -v (assignment workspace)",
            passed=1 if passed else 0,
            output_summary=output_summary,
            learner_explanation="Automated workspace test run",
        )
        db.add(row)
        task.workflow_stage = "7_code_review" if passed else "6_testing"
        task.current_stage = "LEVEL 5 — Code Review" if passed else "LEVEL 4 — Testing"
        db.commit()
        db.refresh(row)

        return RunTestsOut(
            test_run=self._to_test_run_out(row),
            exit_code=exit_code,
            timed_out=timed_out,
        )

    def _to_plan_out(self, row: TaskPlan) -> TaskPlanOut:
        return TaskPlanOut(
            id=row.id,
            task_id=row.task_id,
            investigation_notes=row.investigation_notes,
            problem_understanding=row.problem_understanding,
            likely_cause=row.likely_cause,
            files_to_modify=_loads_list(row.files_to_modify_json),
            proposed_solution=row.proposed_solution,
            potential_risks=row.potential_risks,
            testing_plan=row.testing_plan,
            mentor_approved=bool(row.mentor_approved),
            mentor_feedback=row.mentor_feedback,
            follow_up_questions=_loads_list(row.follow_up_questions_json),
            created_at=row.created_at,
        )

    def _to_test_run_out(self, row: TaskTestRun) -> TaskTestRunOut:
        return TaskTestRunOut(
            id=row.id,
            task_id=row.task_id,
            test_scope=row.test_scope,
            passed=bool(row.passed),
            output_summary=row.output_summary,
            learner_explanation=row.learner_explanation,
            created_at=row.created_at,
        )

    def _to_teach_back_out(self, row: TaskTeachBack) -> TaskTeachBackOut:
        return TaskTeachBackOut(
            id=row.id,
            task_id=row.task_id,
            questions=_loads_list(row.questions_json),
            learner_answers=_loads_list(row.learner_answers_json),
            conceptual_score=row.conceptual_score,
            accuracy_score=row.accuracy_score,
            reasoning_score=row.reasoning_score,
            passed=bool(row.passed),
            mentor_feedback=row.mentor_feedback,
            created_at=row.created_at,
        )

    def _sync_active_task_memory(self, db: Session, task: EngineeringTask) -> None:
        if task.status in ACTIVE_TASK_STATUSES:
            self._memory.upsert_active_task(
                db,
                ActiveTaskUpsert(
                    title=f"{task.ticket_key}: {task.title}",
                    domain=task.technical_domain,
                    stage=task.current_stage,
                    completed_steps=_loads_list(task.verified_requirements_json),
                    outstanding_requirements=_loads_list(task.acceptance_criteria_json),
                    relevant_files=_loads_list(task.relevant_files_json),
                    next_expected_action=task.verification_instructions,
                ),
            )

    def transition_task(
        self,
        db: Session,
        task_id: int,
        to_status: str,
        actor: str = "learner",
        reason: str = "",
    ) -> EngineeringTaskOut:
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")

        allowed = VALID_TRANSITIONS.get(task.status, set())
        if to_status not in allowed:
            raise TaskWorkflowError(
                f"Invalid state transition: '{task.status}' -> '{to_status}'."
            )

        if to_status == "Assigned":
            existing_active = db.scalar(
                select(EngineeringTask)
                .where(EngineeringTask.status.in_(ACTIVE_TASK_STATUSES), EngineeringTask.id != task_id)
                .limit(1)
            )
            if existing_active is not None:
                raise TaskWorkflowError(
                    f"Another primary task is already active ({existing_active.ticket_key}). "
                    "Complete or abandon it before assigning a new one."
                )

        if to_status == "Completed":
            approved_review = db.scalar(
                select(TaskReview)
                .where(TaskReview.task_id == task_id, TaskReview.overall_outcome == "approved")
                .limit(1)
            )
            if approved_review is None:
                raise TaskWorkflowError(
                    "Task cannot be marked Completed without an approved mentor review."
                )

        old_status = task.status
        task.status = to_status
        if to_status == "Assigned" and task.workflow_stage == "1_ticket_assignment":
            task.workflow_stage = "2_understanding"
        elif to_status == "In Progress" and task.current_stage.startswith("LEVEL 1"):
            task.current_stage = "LEVEL 4 — Implementation"
            if task.workflow_stage in ("1_ticket_assignment", "2_understanding"):
                task.workflow_stage = "5_implementation"
        elif to_status == "Under Review":
            task.current_stage = "LEVEL 6 — Code Review"
            task.workflow_stage = "7_code_review"
        elif to_status == "Changes Requested":
            task.workflow_stage = "8_revision"
        elif to_status == "Completed":
            task.current_stage = "LEVEL 8 — Assessment"
            task.workflow_stage = "10_final_assessment"

        db.add(
            TaskStateTransition(
                task_id=task.id,
                from_status=old_status,
                to_status=to_status,
                actor=actor,
                reason=reason,
            )
        )
        db.commit()
        db.refresh(task)
        self._sync_active_task_memory(db, task)
        return self._to_out(task)

    def update_notes(self, db: Session, task_id: int, notes: str) -> EngineeringTaskOut:
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")
        task.learner_notes = notes
        db.commit()
        db.refresh(task)
        return self._to_out(task)

    # --- Progressive Hints ---

    def request_hint(self, db: Session, task_id: int, req: TaskHintRequest) -> TaskHintOut:
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")

        next_level = req.hint_level if req.hint_level is not None else min(4, task.max_hint_level_used + 1)
        if next_level == 5 and not req.allow_full_solution:
            raise TaskWorkflowError(
                "Level 5 (full solution) requires explicit confirmation (allow_full_solution=True)."
            )

        if self._settings.is_gemini_configured:
            prompt = (
                f"Task: {task.title} ({task.technical_domain})\n"
                f"Requirements: {task.implementation_requirements_json}\n"
                f"Hint Level Requested: {next_level}/5\n"
                f"Learner Question: {req.learner_question or 'I am stuck on the next step.'}"
            )
            try:
                client = self._gemini._get_client()
                from google.genai import types
                resp = client.models.generate_content(
                    model=self._settings.gemini_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=TASK_HINT_SYSTEM_PROMPT,
                        temperature=0.3,
                        max_output_tokens=300,
                    ),
                )
                hint_text = (getattr(resp, "text", None) or "").strip()
            except GeminiServiceError:
                hint_text = self._fallback_hint(task, next_level)
        else:
            hint_text = self._fallback_hint(task, next_level)

        task.hints_used_count += 1
        task.max_hint_level_used = max(task.max_hint_level_used, next_level)
        hint = TaskHintLog(task_id=task.id, hint_level=next_level, hint_text=hint_text)
        db.add(hint)
        db.commit()
        db.refresh(hint)
        return TaskHintOut.model_validate(hint)

    def _fallback_hint(self, task: EngineeringTask, level: int) -> str:
        reqs = _loads_list(task.implementation_requirements_json)
        files = _loads_list(task.relevant_files_json)
        if level == 1:
            return f"Hint 1 (Concept): Focus on the core invariant in {task.technical_domain} before editing code."
        if level == 2:
            target = files[0] if files else "the primary module"
            return f"Hint 2 (Location): Inspect `{target}` and trace inputs/outputs around the failing step."
        if level == 3:
            req_text = reqs[0] if reqs else "the primary acceptance criterion"
            return f"Hint 3 (Reasoning): Ensure `{req_text}` holds for boundary cases without mutating shared state."
        if level == 4:
            return "Hint 4 (Example): Write a minimal 3-line assertion reproducing the edge case first, then fix it."
        return "Hint 5 (Full Solution): Request a mentor code walkthrough in the Mentor Workspace for this specific ticket."

    # --- Submission & Engineering Review ---

    def submit_and_review(
        self,
        db: Session,
        task_id: int,
        sub: TaskSubmissionCreate,
    ) -> TaskReviewOut:
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")

        if task.status in ("Assigned", "In Progress", "Changes Requested"):
            self.transition_task(db, task.id, "Under Review", actor="learner", reason="Submitted for review")
            db.refresh(task)
        elif task.status != "Under Review":
            raise TaskWorkflowError(f"Cannot submit task in '{task.status}' status.")

        code_or_diff = sub.code_or_diff
        if not code_or_diff.strip():
            repo_svc = RepoService()
            active_ws = repo_svc.get_active_workspace(db)
            if active_ws is not None:
                diff = repo_svc.get_git_diff(db, active_ws.id)
                if diff.is_git_repo and diff.diff_text.strip():
                    code_or_diff = diff.diff_text[:10000]

        submission = TaskSubmission(
            task_id=task.id,
            submission_summary=sub.submission_summary,
            code_or_diff=code_or_diff,
            verification_evidence_type=sub.verification_evidence_type,
            verification_output=sub.verification_output,
            learner_explanation=sub.learner_explanation,
        )
        db.add(submission)
        db.commit()
        db.refresh(submission)

        criteria = _loads_list(task.acceptance_criteria_json)
        has_verification = bool(sub.verification_output.strip()) or (
            sub.verification_evidence_type == "learner_explanation" and len(sub.learner_explanation.strip()) >= 20
        )

        if self._settings.is_gemini_configured:
            review_prompt = (
                f"Task: {task.title}\n"
                f"Acceptance Criteria: {json.dumps(criteria)}\n"
                f"Rubric: {task.assessment_rubric_json}\n"
                f"Submission Summary: {sub.submission_summary}\n"
                f"Code/Diff:\n{sub.code_or_diff[:4000]}\n"
                f"Verification ({sub.verification_evidence_type}):\n{sub.verification_output[:2000]}\n"
                f"Learner Explanation:\n{sub.learner_explanation[:1500]}"
            )
            review_payload, p_tok, c_tok, t_tok, model_name = self._gemini.generate_structured_json(
                system_prompt=TASK_REVIEW_SYSTEM_PROMPT,
                user_prompt=review_prompt,
                schema_cls=GeneratedReviewPayload,
                temperature=0.2,
            )
            db.add(
                TokenUsageLog(
                    model_name=model_name,
                    operation="task_review",
                    prompt_tokens=p_tok,
                    completion_tokens=c_tok,
                    total_tokens=t_tok,
                    success=True,
                )
            )
        else:
            if not has_verification:
                review_payload = GeneratedReviewPayload(
                    overall_outcome="needs_verification",
                    done_correctly=["Submitted summary of changes."],
                    problems_identified=["No verification output or test result was provided."],
                    missing_requirements=["Provide actual test execution or runtime verification output."],
                    code_quality_notes=["Code verification cannot be confirmed without test output."],
                    improvement_suggestions=["Run the test suite and paste the output."],
                    understanding_questions=[f"What edge cases did you verify for {task.title}?"],
                    recommended_next_action="Run verification tests and resubmit.",
                    verified_requirements=[],
                )
            else:
                review_payload = GeneratedReviewPayload(
                    overall_outcome="approved",
                    done_correctly=["Provided implementation summary and verification output."],
                    problems_identified=[],
                    missing_requirements=[],
                    code_quality_notes=["Submission addresses the stated requirements."],
                    improvement_suggestions=["Consider adding a regression test if not already present."],
                    understanding_questions=["What failure mode could still occur under unexpected input?"],
                    recommended_next_action="Proceed to the next recommended assignment.",
                    verified_requirements=criteria,
                )

        # Enforce backend verification rule even if LLM tried to approve without evidence
        if review_payload.overall_outcome == "approved" and (
            not has_verification or len(review_payload.missing_requirements) > 0
        ):
            review_payload.overall_outcome = "needs_verification"

        review = TaskReview(
            task_id=task.id,
            submission_id=submission.id,
            overall_outcome=review_payload.overall_outcome,
            done_correctly_json=_dumps_list(review_payload.done_correctly),
            problems_identified_json=_dumps_list(review_payload.problems_identified),
            missing_requirements_json=_dumps_list(review_payload.missing_requirements),
            code_quality_notes_json=_dumps_list(review_payload.code_quality_notes),
            improvement_suggestions_json=_dumps_list(review_payload.improvement_suggestions),
            understanding_questions_json=_dumps_list(review_payload.understanding_questions),
            recommended_next_action=review_payload.recommended_next_action,
        )
        db.add(review)
        if review_payload.verified_requirements:
            task.verified_requirements_json = _dumps_list(review_payload.verified_requirements)
        db.commit()
        db.refresh(review)

        # Transition task and record AssessmentEvidence in MemoryService
        if review_payload.overall_outcome == "approved":
            self.transition_task(db, task.id, "Completed", actor="mentor_ai", reason="Review approved")
            outcome_val = "passed"
        else:
            self.transition_task(
                db, task.id, "Changes Requested", actor="mentor_ai", reason=review_payload.recommended_next_action
            )
            outcome_val = "partial" if review_payload.overall_outcome == "needs_verification" else "failed"

        if task.topic_slug:
            topic = db.scalar(select(CurriculumTopic).where(CurriculumTopic.slug == task.topic_slug))
            if topic:
                assistance_map = {
                    0: "independent",
                    1: "conceptual_hint",
                    2: "conceptual_hint",
                    3: "detailed_hint",
                    4: "worked_example",
                    5: "full_solution",
                }
                assistance = assistance_map.get(task.max_hint_level_used, "conceptual_hint")
                self._memory.record_assessment_evidence(
                    db,
                    slug=topic.skill_slug,
                    data=AssessmentEvidenceCreate(
                        evidence_type="independent_implementation",
                        assistance_level=assistance,  # type: ignore[arg-type]
                        outcome=outcome_val,  # type: ignore[arg-type]
                        summary=f"Task {task.ticket_key}: {review_payload.overall_outcome}",
                        task_id=task.id,
                        source="verified_evidence",
                    ),
                    actor="mentor_ai",
                )

        return self._to_review_out(review)

    # --- Guided Workflow: Investigation, Planning, Testing & Teach-Back ---

    def record_investigation(self, db: Session, task_id: int, notes: str) -> EngineeringTaskOut:
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")
        task.learner_notes = notes.strip()
        task.workflow_stage = "3_investigation"
        task.current_stage = "LEVEL 1 — Investigation"
        db.commit()
        db.refresh(task)
        return self._to_out(task)

    def submit_plan(self, db: Session, task_id: int, req: TaskPlanSubmitRequest) -> TaskPlanOut:
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")

        if self._settings.is_gemini_configured:
            prompt = (
                f"Task: {task.title}\nScenario: {task.engineering_scenario}\n"
                f"Understanding: {req.problem_understanding}\n"
                f"Likely Cause: {req.likely_cause}\n"
                f"Files: {', '.join(req.files_to_modify)}\n"
                f"Proposed Solution: {req.proposed_solution}\n"
                f"Risks: {req.potential_risks}\n"
                f"Testing Plan: {req.testing_plan}"
            )
            review, p_tok, c_tok, t_tok, model_name = self._gemini.generate_structured_json(
                system_prompt=(
                    "You are a Senior AI/ML Engineer reviewing a junior engineer's implementation plan. "
                    "Do NOT approve vague or incomplete plans. Ask sharp questions if risks or test cases are missing."
                ),
                user_prompt=prompt,
                schema_cls=GeneratedPlanReviewPayload,
                temperature=0.2,
            )
            db.add(
                TokenUsageLog(
                    model_name=model_name,
                    operation="plan_review",
                    prompt_tokens=p_tok,
                    completion_tokens=c_tok,
                    total_tokens=t_tok,
                    success=True,
                )
            )
        else:
            # Deterministic quality gate: reject weak/vague plans
            is_substantive = (
                len(req.problem_understanding.strip()) >= 20
                and len(req.proposed_solution.strip()) >= 20
                and len(req.testing_plan.strip()) >= 10
                and len(req.files_to_modify) >= 1
            )
            if is_substantive:
                review = GeneratedPlanReviewPayload(
                    approved=True,
                    feedback="Plan covers root cause, target files, and testing strategy. Proceed to implementation.",
                    follow_up_questions=["Watch for boundary inputs during testing."],
                )
            else:
                review = GeneratedPlanReviewPayload(
                    approved=False,
                    feedback="Plan is too brief or missing target files / concrete testing steps. Refine before coding.",
                    follow_up_questions=[
                        "Which specific file and function will you modify?",
                        "What edge-case input will your test verify?",
                    ],
                )

        plan = TaskPlan(
            task_id=task.id,
            investigation_notes=req.investigation_notes or task.learner_notes,
            problem_understanding=req.problem_understanding,
            likely_cause=req.likely_cause,
            files_to_modify_json=_dumps_list(req.files_to_modify),
            proposed_solution=req.proposed_solution,
            potential_risks=req.potential_risks,
            testing_plan=req.testing_plan,
            mentor_approved=1 if review.approved else 0,
            mentor_feedback=review.feedback,
            follow_up_questions_json=_dumps_list(review.follow_up_questions),
        )
        db.add(plan)
        if review.approved:
            task.workflow_stage = "5_implementation"
            task.current_stage = "LEVEL 4 — Implementation"
        else:
            task.workflow_stage = "4_planning"
            task.current_stage = "LEVEL 3 — Planning"
        db.commit()
        db.refresh(plan)
        return self._to_plan_out(plan)

    def record_test_run(self, db: Session, task_id: int, req: TaskTestRunCreate) -> TaskTestRunOut:
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")
        run = TaskTestRun(
            task_id=task.id,
            test_scope=req.test_scope,
            passed=1 if req.passed else 0,
            output_summary=req.output_summary,
            learner_explanation=req.learner_explanation,
        )
        db.add(run)
        task.workflow_stage = "7_code_review" if req.passed else "6_testing"
        task.current_stage = "LEVEL 5 — Verification"
        db.commit()
        db.refresh(run)
        return self._to_test_run_out(run)

    def generate_teach_back_questions(self, db: Session, task_id: int) -> TaskTeachBackOut:
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")

        latest_sub = db.scalar(
            select(TaskSubmission)
            .where(TaskSubmission.task_id == task_id)
            .order_by(TaskSubmission.id.desc())
            .limit(1)
        )
        if self._settings.is_gemini_configured:
            prompt = (
                f"Task: {task.title} ({task.technical_domain})\n"
                f"Submission: {latest_sub.submission_summary if latest_sub else 'None'}\n"
                f"Code/Diff:\n{(latest_sub.code_or_diff[:2500] if latest_sub else '')}"
            )
            q_payload, p_tok, c_tok, t_tok, model_name = self._gemini.generate_structured_json(
                system_prompt=(
                    "Generate 2-3 sharp teach-back questions based on the ticket and code changes "
                    "to verify genuine engineering understanding."
                ),
                user_prompt=prompt,
                schema_cls=GeneratedTeachBackQuestions,
                temperature=0.3,
            )
            db.add(
                TokenUsageLog(
                    model_name=model_name,
                    operation="teach_back_questions",
                    prompt_tokens=p_tok,
                    completion_tokens=c_tok,
                    total_tokens=t_tok,
                    success=True,
                )
            )
            questions = q_payload.questions
        else:
            questions = [
                f"Why did you choose this approach for '{task.title}' over alternatives?",
                f"What edge case or production failure mode could still affect this {task.technical_domain} change?",
            ]

        tb = TaskTeachBack(
            task_id=task.id,
            questions_json=_dumps_list(questions),
        )
        db.add(tb)
        task.workflow_stage = "9_teach_back"
        task.current_stage = "LEVEL 7 — Teach-back"
        db.commit()
        db.refresh(tb)
        return self._to_teach_back_out(tb)

    def evaluate_teach_back(
        self, db: Session, task_id: int, req: TeachBackAnswerRequest
    ) -> TaskTeachBackOut:
        task = db.get(EngineeringTask, task_id)
        if task is None:
            raise TaskWorkflowError(f"Task {task_id} not found.")

        tb = db.scalar(
            select(TaskTeachBack)
            .where(TaskTeachBack.task_id == task_id)
            .order_by(TaskTeachBack.id.desc())
            .limit(1)
        )
        if tb is None:
            raise TaskWorkflowError("Generate teach-back questions before submitting answers.")

        questions = _loads_list(tb.questions_json)
        if self._settings.is_gemini_configured:
            prompt = (
                f"Task: {task.title}\n"
                f"Questions: {json.dumps(questions)}\n"
                f"Learner Answers: {json.dumps(req.answers)}"
            )
            eval_payload, p_tok, c_tok, t_tok, model_name = self._gemini.generate_structured_json(
                system_prompt=(
                    "Evaluate the learner's teach-back answers for conceptual understanding, "
                    "technical accuracy, and independent reasoning. Do not pass superficial answers."
                ),
                user_prompt=prompt,
                schema_cls=GeneratedTeachBackEval,
                temperature=0.2,
            )
            db.add(
                TokenUsageLog(
                    model_name=model_name,
                    operation="teach_back_eval",
                    prompt_tokens=p_tok,
                    completion_tokens=c_tok,
                    total_tokens=t_tok,
                    success=True,
                )
            )
        else:
            substantive = all(len(a.strip()) >= 20 for a in req.answers) and len(req.answers) >= len(questions)
            eval_payload = GeneratedTeachBackEval(
                conceptual_score=80 if substantive else 40,
                accuracy_score=80 if substantive else 45,
                reasoning_score=80 if substantive else 35,
                passed=substantive,
                mentor_feedback=(
                    "Clear explanation of trade-offs and failure modes."
                    if substantive
                    else "Answers are too brief; explain the underlying mechanism and edge cases."
                ),
            )

        tb.learner_answers_json = _dumps_list(req.answers)
        tb.conceptual_score = eval_payload.conceptual_score
        tb.accuracy_score = eval_payload.accuracy_score
        tb.reasoning_score = eval_payload.reasoning_score
        tb.passed = 1 if eval_payload.passed else 0
        tb.mentor_feedback = eval_payload.mentor_feedback

        if eval_payload.passed:
            task.workflow_stage = "10_final_assessment"
            task.current_stage = "LEVEL 8 — Assessment"
            if task.topic_slug:
                topic = db.scalar(select(CurriculumTopic).where(CurriculumTopic.slug == task.topic_slug))
                if topic:
                    self._memory.record_assessment_evidence(
                        db,
                        slug=topic.skill_slug,
                        data=AssessmentEvidenceCreate(
                            evidence_type="code_explanation",
                            assistance_level="independent",
                            outcome="passed",
                            summary=f"Teach-back passed for {task.ticket_key} (avg={(eval_payload.conceptual_score + eval_payload.accuracy_score + eval_payload.reasoning_score)//3}%)",
                            task_id=task.id,
                            source="verified_evidence",
                        ),
                        actor="mentor_ai",
                    )

        db.commit()
        db.refresh(tb)
        return self._to_teach_back_out(tb)
