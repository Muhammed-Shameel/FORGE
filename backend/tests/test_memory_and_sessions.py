from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_mentor_service
from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.schemas.memory import (
    ActiveTaskUpsert,
    AssessmentEvidenceCreate,
    LearnerProfileUpdate,
    MemoryProposal,
    ProposedEvent,
    ProposedSkillUpdate,
)
from app.schemas.mentor import MentorStructuredOutput
from app.services.context_service import ContextService
from app.services.gemini_service import GeminiResult, GeminiService
from app.services.memory_service import (
    MemoryService,
    UnauthorizedMemoryMutationError,
    seed_initial_memory,
)
from app.services.mentor_service import MentorService


def test_profile_create_and_learner_update(client: TestClient) -> None:
    res = client.get("/api/memory/profile")
    assert res.status_code == 200
    assert res.json()["display_name"] == "Learner"

    upd = client.put(
        "/api/memory/profile",
        json={
            "display_name": "Alex",
            "background": "CS undergrad",
            "learning_objectives": "Master PyTorch training loops",
        },
    )
    assert upd.status_code == 200
    data = upd.json()
    assert data["display_name"] == "Alex"
    assert data["background"] == "CS undergrad"


def test_prevent_unauthorized_ai_profile_update(test_db_session: Session) -> None:
    mem = MemoryService()
    with pytest.raises(UnauthorizedMemoryMutationError):
        mem.update_profile(
            test_db_session,
            LearnerProfileUpdate(display_name="HackedByAI"),
            actor="mentor_ai",
        )

    logs = mem.list_audit_logs(test_db_session)
    assert any(l.action == "rejected_proposal" and l.actor == "mentor_ai" for l in logs)


def test_ai_proposal_profile_override_is_rejected_and_audited(
    test_db_session: Session,
) -> None:
    mem = MemoryService()
    mem.update_profile(
        test_db_session,
        LearnerProfileUpdate(display_name="Jordan"),
        actor="learner",
    )

    proposal = MemoryProposal(
        profile_override_attempt={"display_name": "Overwrite"},
        new_events=[
            ProposedEvent(
                domain="PyTorch",
                event_type="struggle",
                description="Struggled with tensor broadcasting.",
                outcome="needs_work",
                skill_refs=["pytorch"],
            )
        ],
    )
    mem.apply_mentor_proposal(test_db_session, proposal)

    # Profile must remain unchanged
    assert mem.get_profile(test_db_session).display_name == "Jordan"
    # Valid event in the same proposal should still be persisted
    events = mem.list_episodic_memories(test_db_session)
    assert len(events) == 1
    assert events[0].domain == "PyTorch"
    logs = mem.list_audit_logs(test_db_session)
    assert any(l.action == "rejected_proposal" for l in logs)


def test_skill_registry_and_evidence_without_score_inflation(
    test_db_session: Session,
) -> None:
    mem = MemoryService()
    skills = mem.list_skills(test_db_session)
    assert len(skills) == 20

    # Full solution must NOT inflate skill past "Introduced"
    after_solution = mem.record_assessment_evidence(
        test_db_session,
        "pytorch",
        AssessmentEvidenceCreate(
            evidence_type="independent_implementation",
            assistance_level="full_solution",
            outcome="passed",
            summary="Copied full training loop solution.",
        ),
    )
    assert after_solution.proficiency_state == "Introduced"
    assert after_solution.successful_demonstrations == 0

    # Independent pass advances state legitimately
    after_indep = mem.record_assessment_evidence(
        test_db_session,
        "pytorch",
        AssessmentEvidenceCreate(
            evidence_type="independent_implementation",
            assistance_level="independent",
            outcome="passed",
            summary="Implemented custom Dataset and DataLoader independently.",
        ),
        competency_note="Custom Dataset implementation",
    )
    assert after_indep.proficiency_state == "Practising"
    assert after_indep.successful_demonstrations == 1

    evidence = mem.list_skill_evidence(test_db_session, "pytorch")
    assert len(evidence) == 2


def test_episodic_and_semantic_memory_correction(client: TestClient, test_db_session: Session) -> None:
    mem = MemoryService()
    ev = mem.record_episodic_memory(
        test_db_session,
        domain="SQL",
        event_type="misconception",
        description="AI thought learner confused LEFT JOIN with INNER JOIN.",
        outcome="needs_work",
    )
    sem = mem.upsert_semantic_memory(
        test_db_session,
        domain="SQL",
        statement="Needs practice with LEFT JOIN.",
    )

    patch_ev = client.patch(
        f"/api/memory/episodic/{ev.id}",
        json={"description": "Learner actually understood LEFT JOIN; typo in WHERE clause.", "outcome": "positive"},
    )
    assert patch_ev.status_code == 200
    assert patch_ev.json()["is_corrected"] is True

    patch_sem = client.patch(
        f"/api/memory/semantic/{sem.id}",
        json={"statement": "Understands SQL JOINs well."},
    )
    assert patch_sem.status_code == 200
    assert patch_sem.json()["source"] == "user_corrected"


def test_session_start_end_and_resume(client: TestClient, test_db_session: Session) -> None:
    mem = MemoryService()
    mem.upsert_active_task(
        test_db_session,
        ActiveTaskUpsert(
            title="Fix NaN loss in PyTorch loop",
            domain="PyTorch",
            stage="LEVEL 2 — Understanding",
            completed_steps=["Inspected train.py"],
            next_expected_action="Check learning rate and gradient clipping",
        ),
    )

    start_res = client.post("/api/sessions/start")
    assert start_res.status_code == 200
    sess_id = start_res.json()["session"]["id"]

    mem.record_episodic_memory(
        test_db_session,
        domain="PyTorch",
        event_type="bug_identified",
        description="Identified missing zero_grad() call.",
        outcome="positive",
        session_id=sess_id,
    )

    end_res = client.post(
        "/api/sessions/end",
        json={"unresolved_questions": ["Should we clip gradients by norm or value?"]},
    )
    assert end_res.status_code == 200
    assert end_res.json()["status"] == "ended"
    assert "Fix NaN loss in PyTorch loop" in end_res.json()["summary"]

    resume_res = client.post("/api/sessions/resume")
    assert resume_res.status_code == 200
    resumed = resume_res.json()
    assert resumed["resumed_from_previous"] is True
    assert "Fix NaN loss in PyTorch loop" in resumed["greeting"]


def test_context_retrieval_filters_unrelated_domains_and_caps_history(
    test_db_session: Session, test_settings: Settings
) -> None:
    mem = MemoryService()
    # Unrelated SQL & NLP memories
    mem.record_episodic_memory(
        test_db_session,
        domain="SQL",
        event_type="implementation",
        description="Wrote a SQL window function.",
        outcome="positive",
    )
    mem.record_episodic_memory(
        test_db_session,
        domain="NLP",
        event_type="explanation",
        description="Explained TF-IDF weighting.",
        outcome="positive",
    )
    # Relevant PyTorch memory
    mem.record_episodic_memory(
        test_db_session,
        domain="PyTorch",
        event_type="struggle",
        description="Struggled with PyTorch tensor broadcasting.",
        outcome="needs_work",
    )

    ctx_svc = ContextService(test_settings)
    assembled = ctx_svc.build_context(
        test_db_session,
        current_user_text="Why does my PyTorch tensor broadcasting fail here?",
    )

    assert assembled.debug.active_domain == "PyTorch"
    assert assembled.debug.episodic_memories_included == 1
    assert assembled.debug.episodic_memories_excluded == 2
    assert "SQL" in assembled.debug.excluded_domains
    assert "NLP" in assembled.debug.excluded_domains
    assert "PyTorch tensor broadcasting" in assembled.debug.assembled_context_preview
    assert "SQL window function" not in assembled.debug.assembled_context_preview


def test_malformed_gemini_memory_proposal_handled_gracefully(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(_env_file=None, gemini_api_key="test-key", gemini_model="gemini-test")
    svc = GeminiService(settings)

    fake_response = SimpleNamespace(
        text='{"reply": "Check shapes.", "memory_proposal": "INVALID_NOT_AN_OBJECT"}',
        usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5, total_token_count=15),
    )

    class FakeModels:
        def generate_content(self, **_kwargs):
            return fake_response

    monkeypatch.setattr(svc, "_get_client", lambda: SimpleNamespace(models=FakeModels()))
    result = svc.generate_mentor_response("sys", [{"role": "user", "parts": [{"text": "hi"}]}])
    assert result.structured.memory_proposal is None
    assert "Check shapes." in result.structured.reply


def test_state_persists_across_app_restarts(tmp_path: Path) -> None:
    db_file = tmp_path / "restart_test.db"
    db_url = f"sqlite:///{db_file}"

    def make_client():
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)
        with SessionMaker() as s:
            seed_initial_memory(s)

        app = create_app()
        settings = Settings(_env_file=None, database_url=db_url, gemini_api_key="")

        def override_db():
            s = SessionMaker()
            try:
                yield s
            finally:
                s.close()

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_settings] = lambda: settings
        return TestClient(app), engine

    # Run 1: Create profile, active task, and end a session
    client1, engine1 = make_client()
    with client1:
        client1.put("/api/memory/profile", json={"display_name": "PersistedUser"})
        client1.put(
            "/api/memory/task",
            json={
                "title": "Implement BatchNorm forward pass",
                "domain": "Deep learning",
                "stage": "LEVEL 4 — Implementation",
                "next_expected_action": "Compute running mean/var",
            },
        )
        client1.post("/api/sessions/start")
        client1.post("/api/sessions/end")
    engine1.dispose()

    # Run 2: Fresh app & engine against same SQLite file
    client2, engine2 = make_client()
    with client2:
        prof = client2.get("/api/memory/profile").json()
        assert prof["display_name"] == "PersistedUser"

        task = client2.get("/api/memory/task").json()
        assert task["title"] == "Implement BatchNorm forward pass"

        resumed = client2.post("/api/sessions/resume").json()
        assert resumed["resumed_from_previous"] is True
        assert "Implement BatchNorm forward pass" in resumed["greeting"]
    engine2.dispose()
