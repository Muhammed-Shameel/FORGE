from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_task_service
from app.db.session import get_db
from app.schemas.tasks import (
    CurriculumTopicOut,
    CurriculumTrackOut,
    EngineeringTaskOut,
    InvestigationUpdateRequest,
    RunTestsOut,
    StartWorkingOut,
    TaskDetailOut,
    TaskGenerateRequest,
    TaskHintOut,
    TaskHintRequest,
    TaskNotesUpdate,
    TaskPlanOut,
    TaskPlanSubmitRequest,
    TaskReviewOut,
    TaskSubmissionCreate,
    TaskTeachBackOut,
    TaskTestRunCreate,
    TaskTestRunOut,
    TaskTransitionRequest,
    TeachBackAnswerRequest,
)
from app.services.gemini_service import GeminiServiceError
from app.services.task_service import TaskService, TaskWorkflowError

router = APIRouter(tags=["tasks"])


@router.get("/curriculum/tracks", response_model=list[CurriculumTrackOut])
def list_tracks(
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> list[CurriculumTrackOut]:
    return task_service.list_tracks(db)


@router.get("/curriculum/topics", response_model=list[CurriculumTopicOut])
def list_topics(
    track_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> list[CurriculumTopicOut]:
    return task_service.list_topics(db, track_code=track_code)


@router.get("/tasks", response_model=list[EngineeringTaskOut])
def list_tasks(
    status_filter: str | None = Query(default=None, alias="status"),
    domain: str | None = Query(default=None),
    difficulty: int | None = Query(default=None, ge=1, le=5),
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> list[EngineeringTaskOut]:
    return task_service.list_tasks(db, status=status_filter, domain=domain, difficulty=difficulty)


@router.post("/tasks/generate", response_model=EngineeringTaskOut)
def generate_task(
    payload: TaskGenerateRequest,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> EngineeringTaskOut:
    try:
        return task_service.generate_task(db, payload)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/investigation", response_model=EngineeringTaskOut)
def record_investigation(
    task_id: int,
    payload: InvestigationUpdateRequest,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> EngineeringTaskOut:
    try:
        return task_service.record_investigation(db, task_id, payload.investigation_notes)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/plan", response_model=TaskPlanOut)
def submit_plan(
    task_id: int,
    payload: TaskPlanSubmitRequest,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskPlanOut:
    try:
        return task_service.submit_plan(db, task_id, payload)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/tests", response_model=TaskTestRunOut)
def record_test_run(
    task_id: int,
    payload: TaskTestRunCreate,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskTestRunOut:
    try:
        return task_service.record_test_run(db, task_id, payload)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/teach-back/questions", response_model=TaskTeachBackOut)
def generate_teach_back_questions(
    task_id: int,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskTeachBackOut:
    try:
        return task_service.generate_teach_back_questions(db, task_id)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/teach-back/evaluate", response_model=TaskTeachBackOut)
def evaluate_teach_back(
    task_id: int,
    payload: TeachBackAnswerRequest,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskTeachBackOut:
    try:
        return task_service.evaluate_teach_back(db, task_id, payload)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/start-working", response_model=StartWorkingOut)
def start_working(
    task_id: int,
    open_vscode: bool = Query(default=True),
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> StartWorkingOut:
    try:
        return task_service.start_working(db, task_id, open_vscode=open_vscode)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/run-tests", response_model=RunTestsOut)
def run_workspace_tests(
    task_id: int,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> RunTestsOut:
    try:
        return task_service.run_workspace_tests(db, task_id)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/tasks/{task_id}", response_model=TaskDetailOut)
def get_task_detail(
    task_id: int,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskDetailOut:
    try:
        return task_service.get_task_detail(db, task_id)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/transition", response_model=EngineeringTaskOut)
def transition_task(
    task_id: int,
    payload: TaskTransitionRequest,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> EngineeringTaskOut:
    try:
        return task_service.transition_task(
            db, task_id, payload.to_status, actor="learner", reason=payload.reason
        )
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch("/tasks/{task_id}/notes", response_model=EngineeringTaskOut)
def update_task_notes(
    task_id: int,
    payload: TaskNotesUpdate,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> EngineeringTaskOut:
    try:
        return task_service.update_notes(db, task_id, payload.learner_notes)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/hints", response_model=TaskHintOut)
def request_task_hint(
    task_id: int,
    payload: TaskHintRequest,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskHintOut:
    try:
        return task_service.request_hint(db, task_id, payload)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/submit", response_model=TaskReviewOut)
def submit_task_for_review(
    task_id: int,
    payload: TaskSubmissionCreate,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskReviewOut:
    try:
        return task_service.submit_and_review(db, task_id, payload)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/investigation", response_model=EngineeringTaskOut)
def record_investigation(
    task_id: int,
    payload: InvestigationUpdateRequest,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> EngineeringTaskOut:
    try:
        return task_service.record_investigation(db, task_id, payload.investigation_notes)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/plan", response_model=TaskPlanOut)
def submit_plan(
    task_id: int,
    payload: TaskPlanSubmitRequest,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskPlanOut:
    try:
        return task_service.submit_plan(db, task_id, payload)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/tests", response_model=TaskTestRunOut)
def record_test_run(
    task_id: int,
    payload: TaskTestRunCreate,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskTestRunOut:
    try:
        return task_service.record_test_run(db, task_id, payload)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/teach-back/questions", response_model=TaskTeachBackOut)
def generate_teach_back_questions(
    task_id: int,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskTeachBackOut:
    try:
        return task_service.generate_teach_back_questions(db, task_id)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/teach-back/evaluate", response_model=TaskTeachBackOut)
def evaluate_teach_back(
    task_id: int,
    payload: TeachBackAnswerRequest,
    db: Session = Depends(get_db),
    task_service: TaskService = Depends(get_task_service),
) -> TaskTeachBackOut:
    try:
        return task_service.evaluate_teach_back(db, task_id, payload)
    except TaskWorkflowError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
