from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.schemas.memory import AssessmentEvidenceCreate
from app.schemas.tasks import TaskGenerateRequest
from app.services.gemini_service import GeminiService, GeminiServiceError
from app.services.memory_service import MemoryService
from app.services.task_service import TaskService, TaskWorkflowError


def test_curriculum_tracks_topics_and_prerequisites(client: TestClient) -> None:
    tracks = client.get("/api/curriculum/tracks").json()
    assert len(tracks) == 8
    assert {t["code"] for t in tracks} == {"A", "B", "C", "D", "E", "F", "G", "H"}

    topics = client.get("/api/curriculum/topics").json()
    assert len(topics) >= 20
    pytorch_topic = next(t for t in topics if t["slug"] == "pytorch_basics")
    assert "tensor_operations" in pytorch_topic["prerequisites"]
    assert pytorch_topic["prerequisites_met"] is False


def test_prerequisite_enforcement_and_adaptive_difficulty(
    test_db_session: Session, test_settings: Settings
) -> None:
    mem = MemoryService()
    svc = TaskService(test_settings, GeminiService(test_settings), mem)

    # Attempting advanced topic without prerequisites must fail
    with pytest.raises(TaskWorkflowError, match="Missing prerequisites"):
        svc.generate_task(test_db_session, TaskGenerateRequest(topic_slug="pytorch_basics"))

    # Adaptive difficulty starts at 1 for unintroduced skill
    assert svc.compute_recommended_difficulty(test_db_session, "python") == 1

    # Advance python skill via independent evidence -> difficulty rises
    mem.record_assessment_evidence(
        test_db_session,
        "python",
        AssessmentEvidenceCreate(
            evidence_type="independent_implementation",
            assistance_level="independent",
            outcome="passed",
            summary="Implemented CLI parser independently.",
        ),
    )
    assert svc.compute_recommended_difficulty(test_db_session, "python") == 2


def test_task_generation_persists_and_rejects_malformed_gemini(
    client: TestClient, test_db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Offline deterministic generation works and persists
    res = client.post("/api/tasks/generate", json={"topic_slug": "python_fundamentals"})
    assert res.status_code == 200
    created = res.json()
    assert created["status"] == "Available"
    assert created["track_code"] == "A"

    # Malformed Gemini task JSON must be rejected
    settings = Settings(_env_file=None, gemini_api_key="test-key", gemini_model="gemini-test")
    gem = GeminiService(settings)

    class FakeModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(text='{"title": "Too short"}')

    monkeypatch.setattr(gem, "_get_client", lambda: SimpleNamespace(models=FakeModels()))
    svc = TaskService(settings, gem, MemoryService())
    with pytest.raises(GeminiServiceError, match="Malformed JSON"):
        svc.generate_task(test_db_session, TaskGenerateRequest(topic_slug="python_fundamentals"))


def test_task_lifecycle_single_active_and_completion_gate(client: TestClient) -> None:
    tasks = client.get("/api/tasks").json()
    assert len(tasks) >= 2
    t1, t2 = tasks[0], tasks[1]

    # Assign t1
    r1 = client.post(f"/api/tasks/{t1['id']}/transition", json={"to_status": "Assigned"})
    assert r1.status_code == 200
    assert r1.json()["status"] == "Assigned"

    # Assigning t2 while t1 is active must fail
    r2 = client.post(f"/api/tasks/{t2['id']}/transition", json={"to_status": "Assigned"})
    assert r2.status_code == 400

    # Invalid transition Assigned -> Completed must fail
    r_bad = client.post(f"/api/tasks/{t1['id']}/transition", json={"to_status": "Completed"})
    assert r_bad.status_code == 400


def test_progressive_hints_and_solution_gate(client: TestClient) -> None:
    tasks = client.get("/api/tasks").json()
    t1 = tasks[0]
    client.post(f"/api/tasks/{t1['id']}/transition", json={"to_status": "Assigned"})

    h1 = client.post(f"/api/tasks/{t1['id']}/hints", json={})
    assert h1.status_code == 200
    assert h1.json()["hint_level"] == 1

    h2 = client.post(f"/api/tasks/{t1['id']}/hints", json={})
    assert h2.status_code == 200
    assert h2.json()["hint_level"] == 2

    # Level 5 blocked without explicit allow_full_solution=True
    h5_blocked = client.post(f"/api/tasks/{t1['id']}/hints", json={"hint_level": 5})
    assert h5_blocked.status_code == 400

    h5_ok = client.post(
        f"/api/tasks/{t1['id']}/hints",
        json={"hint_level": 5, "allow_full_solution": True},
    )
    assert h5_ok.status_code == 200
    assert h5_ok.json()["hint_level"] == 5


def test_submission_requires_verification_and_updates_memory(client: TestClient) -> None:
    tasks = client.get("/api/tasks").json()
    t1 = next(t for t in tasks if t["ticket_key"] == "FORGE-101")
    client.post(f"/api/tasks/{t1['id']}/transition", json={"to_status": "Assigned"})
    client.post(f"/api/tasks/{t1['id']}/transition", json={"to_status": "In Progress"})

    # Submit WITHOUT verification output -> needs_verification, not Completed
    rev1 = client.post(
        f"/api/tasks/{t1['id']}/submit",
        json={
            "submission_summary": "Updated imputer to use median.",
            "code_or_diff": "imputer = SimpleImputer(strategy='median')",
            "verification_evidence_type": "test_execution",
            "verification_output": "",
            "learner_explanation": "Used median.",
        },
    )
    assert rev1.status_code == 200
    assert rev1.json()["overall_outcome"] == "needs_verification"

    # Resubmit WITH verification output -> approved & Completed + skill evidence recorded
    rev2 = client.post(
        f"/api/tasks/{t1['id']}/submit",
        json={
            "submission_summary": "Updated imputer and added edge-case tests.",
            "code_or_diff": "imputer = SimpleImputer(strategy='median')",
            "verification_evidence_type": "test_execution",
            "verification_output": "3 passed in 0.12s",
            "learner_explanation": "Median avoids outlier skew and fitting on train prevents leakage.",
        },
    )
    assert rev2.status_code == 200
    assert rev2.json()["overall_outcome"] == "approved"

    detail = client.get(f"/api/tasks/{t1['id']}").json()
    assert detail["task"]["status"] == "Completed"
    assert detail["task"]["completion_percent"] == 100

    ev = client.get("/api/memory/skills/pandas/evidence").json()
    assert len(ev) >= 1
