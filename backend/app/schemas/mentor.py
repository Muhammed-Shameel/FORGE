from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.memory import ContextDebugInfo, MemoryProposal


class MentorStructuredOutput(BaseModel):
    """Structured JSON response expected from Gemini for mentor turns."""

    reply: str = Field(..., description="The mentor's concise, technical response.")
    teaching_level: str = Field(
        default="LEVEL 1 — Investigation",
        description="Current teaching protocol level.",
    )
    hint_level: int = Field(
        default=0,
        ge=0,
        le=4,
        description="Progressive hint level used (0 if none, 1-4).",
    )
    next_focus: str = Field(
        default="Inspect the problem and share your observations.",
        description="Short actionable next step for the learner.",
    )
    memory_proposal: MemoryProposal | None = Field(
        default=None,
        description="Optional structured memory updates proposed by the mentor.",
    )


class ChatRequest(BaseModel):
    """Incoming mentor chat message from the learner."""

    message: str = Field(..., min_length=1, max_length=8000)


class MentorMessageOut(BaseModel):
    """Serialized mentor or user message."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int | None = None
    role: str
    content: str
    teaching_level: str | None = None
    hint_level: int | None = None
    next_focus: str | None = None
    model_name: str | None = None
    prompt_version: str | None = None
    created_at: datetime


class TokenUsageSummary(BaseModel):
    """Token usage for a single Gemini call."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatResponse(BaseModel):
    """Response returned after processing a mentor chat turn."""

    user_message: MentorMessageOut
    mentor_message: MentorMessageOut
    token_usage: TokenUsageSummary
    context_debug: ContextDebugInfo | None = None


class MentorStatsOut(BaseModel):
    """Aggregated mentor and token usage statistics."""

    total_messages: int
    user_messages: int
    mentor_messages: int
    total_api_calls: int
    successful_api_calls: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int


class HealthOut(BaseModel):
    """Application health check response."""

    status: str
    app_name: str
    version: str
    database_ok: bool
    gemini_configured: bool
    gemini_model: str


class SettingsOut(BaseModel):
    """Safe, non-secret configuration exposed to the frontend."""

    gemini_configured: bool
    gemini_model: str
    gemini_timeout_seconds: int
    mentor_recent_history_limit: int
    prompt_version: str


class ConnectionTestOut(BaseModel):
    """Result of testing the Gemini API connection."""

    ok: bool
    model_name: str
    message: str
    total_tokens: int = 0
