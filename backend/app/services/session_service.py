from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.memory import ActiveTask, EpisodicMemory, LearningSession
from app.models.mentor import MentorMessage
from app.schemas.memory import (
    LearningSessionOut,
    SessionEndRequest,
    SessionStartResponse,
)

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _loads_list(raw: str) -> list[str]:
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except json.JSONDecodeError:
        return []


class SessionService:
    """Manages learning session lifecycle, deterministic handoff summaries, and resume."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _to_out(self, row: LearningSession) -> LearningSessionOut:
        return LearningSessionOut(
            id=row.id,
            status=row.status,
            started_at=row.started_at,
            ended_at=row.ended_at,
            active_task_id=row.active_task_id,
            active_task_title=row.active_task_title,
            summary=row.summary,
            key_outcomes=_loads_list(row.key_outcomes_json),
            unresolved_questions=_loads_list(row.unresolved_questions_json),
            next_action=row.next_action,
        )

    def list_sessions(self, db: Session, limit: int = 20) -> list[LearningSessionOut]:
        rows = list(
            db.scalars(
                select(LearningSession).order_by(LearningSession.id.desc()).limit(min(max(1, limit), 100))
            ).all()
        )
        return [self._to_out(r) for r in rows]

    def get_active_session(self, db: Session) -> LearningSession | None:
        return db.scalar(
            select(LearningSession)
            .where(LearningSession.status == "active")
            .order_by(LearningSession.id.desc())
            .limit(1)
        )

    def get_current_or_latest(self, db: Session) -> LearningSessionOut | None:
        active = self.get_active_session(db)
        if active:
            return self._to_out(active)
        latest = db.scalar(select(LearningSession).order_by(LearningSession.id.desc()).limit(1))
        return self._to_out(latest) if latest else None

    def _build_grounded_greeting(
        self,
        latest_ended: LearningSession | None,
        active_task: ActiveTask | None,
    ) -> tuple[str, bool]:
        if latest_ended is None and active_task is None:
            return (
                "Welcome to FORGE. No previous session is recorded yet. "
                "Tell me what AI/ML engineering problem or codebase you want to work on.",
                False,
            )

        parts: list[str] = []
        if latest_ended and latest_ended.summary:
            parts.append(f"Last session: {latest_ended.summary}")
        if active_task:
            completed = _loads_list(active_task.completed_steps_json)
            last_step = completed[-1] if completed else "no completed steps yet"
            parts.append(
                f"Active task '{active_task.title}' ({active_task.stage}) — "
                f"last completed: {last_step}."
            )
            if active_task.next_expected_action:
                parts.append(f"Next action: {active_task.next_expected_action}")
        elif latest_ended and latest_ended.next_action:
            parts.append(f"Recommended next step: {latest_ended.next_action}")

        return (" ".join(parts), True)

    def start_session(self, db: Session) -> SessionStartResponse:
        active = self.get_active_session(db)
        active_task = db.scalar(
            select(ActiveTask)
            .where(ActiveTask.status == "active")
            .order_by(ActiveTask.id.desc())
            .limit(1)
        )
        latest_ended = db.scalar(
            select(LearningSession)
            .where(LearningSession.status == "ended")
            .order_by(LearningSession.id.desc())
            .limit(1)
        )

        if active is not None:
            greeting, resumed = self._build_grounded_greeting(latest_ended, active_task)
            return SessionStartResponse(
                session=self._to_out(active),
                greeting=greeting,
                resumed_from_previous=resumed,
            )

        session = LearningSession(
            status="active",
            active_task_id=active_task.id if active_task else None,
            active_task_title=active_task.title if active_task else None,
        )
        db.add(session)
        db.commit()
        db.refresh(session)

        greeting, resumed = self._build_grounded_greeting(latest_ended, active_task)
        return SessionStartResponse(
            session=self._to_out(session),
            greeting=greeting,
            resumed_from_previous=resumed,
        )

    def end_session(self, db: Session, req: SessionEndRequest | None = None) -> LearningSessionOut:
        active = self.get_active_session(db)
        if active is None:
            raise ValueError("No active learning session to end.")

        active_task = db.scalar(
            select(ActiveTask)
            .where(ActiveTask.status == "active")
            .order_by(ActiveTask.id.desc())
            .limit(1)
        )
        session_events = list(
            db.scalars(
                select(EpisodicMemory)
                .where(EpisodicMemory.session_id == active.id)
                .order_by(EpisodicMemory.id.asc())
            ).all()
        )
        session_msgs = list(
            db.scalars(
                select(MentorMessage)
                .where(MentorMessage.session_id == active.id)
                .order_by(MentorMessage.id.asc())
            ).all()
        )

        outcomes = [ev.description for ev in session_events[:5]]
        summary_parts: list[str] = []
        if active_task:
            active.active_task_id = active_task.id
            active.active_task_title = active_task.title
            summary_parts.append(f"Worked on '{active_task.title}' ({active_task.stage}).")
        if outcomes:
            summary_parts.append("Key events: " + "; ".join(outcomes[:3]) + ".")
        elif session_msgs:
            summary_parts.append(f"Exchanged {len(session_msgs)} mentoring messages.")
        else:
            summary_parts.append("Session ended with no recorded activity.")

        max_summary = max(100, self._settings.context_max_summary_chars)
        active.summary = " ".join(summary_parts)[:max_summary]
        active.key_outcomes_json = json.dumps(outcomes, ensure_ascii=False)

        unresolved = req.unresolved_questions if req else []
        active.unresolved_questions_json = json.dumps(unresolved, ensure_ascii=False)

        next_act = (req.next_action if req and req.next_action else None) or (
            active_task.next_expected_action if active_task and active_task.next_expected_action else None
        )
        active.next_action = next_act
        active.status = "ended"
        active.ended_at = _utc_now()

        db.commit()
        db.refresh(active)
        return self._to_out(active)

    def resume_session(self, db: Session) -> SessionStartResponse:
        """Resume active session or start a new one grounded in the latest ended session and task."""
        return self.start_session(db)
