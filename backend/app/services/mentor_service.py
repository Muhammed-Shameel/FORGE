from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.mentor import MentorMessage, TokenUsageLog
from app.prompts.mentor_system import MENTOR_SYSTEM_PROMPT, PROMPT_VERSION
from app.schemas.mentor import (
    ChatResponse,
    MentorMessageOut,
    MentorStatsOut,
    TokenUsageSummary,
)
from app.services.context_service import ContextService
from app.services.gemini_service import GeminiService, GeminiServiceError
from app.services.memory_service import MemoryService
from app.services.session_service import SessionService

logger = logging.getLogger(__name__)


class MentorService:
    """Orchestrates mentor chat turns using token-efficient context retrieval and validated memory."""

    def __init__(
        self,
        settings: Settings,
        gemini_service: GeminiService,
        context_service: ContextService | None = None,
        memory_service: MemoryService | None = None,
        session_service: SessionService | None = None,
    ) -> None:
        self._settings = settings
        self._gemini = gemini_service
        self._context = context_service or ContextService(settings)
        self._memory = memory_service or MemoryService()
        self._sessions = session_service or SessionService(settings)

    def chat(self, db: Session, user_text: str) -> ChatResponse:
        """Persist learner message, assemble compact context, call Gemini, and validate proposals."""
        active_session = self._sessions.get_active_session(db)
        if active_session is None:
            started = self._sessions.start_session(db)
            session_id = started.session.id
        else:
            session_id = active_session.id

        user_msg = MentorMessage(
            session_id=session_id,
            role="user",
            content=user_text.strip(),
        )
        db.add(user_msg)
        db.commit()
        db.refresh(user_msg)

        assembled = self._context.build_context(
            db=db,
            current_user_text=user_text.strip(),
            session_id=session_id,
        )

        try:
            result = self._gemini.generate_mentor_response(
                system_prompt=MENTOR_SYSTEM_PROMPT,
                conversation_contents=assembled.conversation_contents,
            )
        except GeminiServiceError as exc:
            db.add(
                TokenUsageLog(
                    model_name=self._settings.gemini_model,
                    operation="mentor_chat",
                    prompt_tokens=0,
                    completion_tokens=0,
                    total_tokens=0,
                    success=False,
                    error_message=str(exc),
                )
            )
            db.commit()
            raise

        db.add(
            TokenUsageLog(
                model_name=result.model_name,
                operation="mentor_chat",
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                success=True,
            )
        )

        mentor_msg = MentorMessage(
            session_id=session_id,
            role="mentor",
            content=result.structured.reply,
            teaching_level=result.structured.teaching_level,
            hint_level=result.structured.hint_level,
            next_focus=result.structured.next_focus,
            model_name=result.model_name,
            prompt_version=PROMPT_VERSION,
        )
        db.add(mentor_msg)
        db.commit()
        db.refresh(mentor_msg)

        if result.structured.memory_proposal is not None:
            self._memory.apply_mentor_proposal(
                db=db,
                proposal=result.structured.memory_proposal,
                session_id=session_id,
            )

        return ChatResponse(
            user_message=MentorMessageOut.model_validate(user_msg),
            mentor_message=MentorMessageOut.model_validate(mentor_msg),
            token_usage=TokenUsageSummary(
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
            ),
            context_debug=assembled.debug,
        )

    def get_history(self, db: Session, limit: int = 50) -> list[MentorMessageOut]:
        """Return recent messages in chronological order."""
        safe_limit = min(max(1, limit), 200)
        stmt = select(MentorMessage).order_by(MentorMessage.id.desc()).limit(safe_limit)
        rows = list(reversed(list(db.scalars(stmt).all())))
        return [MentorMessageOut.model_validate(row) for row in rows]

    def get_stats(self, db: Session) -> MentorStatsOut:
        """Return aggregated message and token usage statistics from SQLite."""
        total_messages = db.scalar(select(func.count(MentorMessage.id))) or 0
        user_messages = db.scalar(
            select(func.count(MentorMessage.id)).where(MentorMessage.role == "user")
        ) or 0
        mentor_messages = db.scalar(
            select(func.count(MentorMessage.id)).where(MentorMessage.role == "mentor")
        ) or 0

        total_api_calls = db.scalar(select(func.count(TokenUsageLog.id))) or 0
        successful_api_calls = db.scalar(
            select(func.count(TokenUsageLog.id)).where(TokenUsageLog.success.is_(True))
        ) or 0
        total_prompt_tokens = db.scalar(select(func.coalesce(func.sum(TokenUsageLog.prompt_tokens), 0))) or 0
        total_completion_tokens = db.scalar(select(func.coalesce(func.sum(TokenUsageLog.completion_tokens), 0))) or 0
        total_tokens = db.scalar(select(func.coalesce(func.sum(TokenUsageLog.total_tokens), 0))) or 0

        return MentorStatsOut(
            total_messages=int(total_messages),
            user_messages=int(user_messages),
            mentor_messages=int(mentor_messages),
            total_api_calls=int(total_api_calls),
            successful_api_calls=int(successful_api_calls),
            total_prompt_tokens=int(total_prompt_tokens),
            total_completion_tokens=int(total_completion_tokens),
            total_tokens=int(total_tokens),
        )
