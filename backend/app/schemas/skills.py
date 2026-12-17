from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class SkillBase(BaseModel):
    code: str
    title: str
    description: str | None = None
    category: str = "core"
    difficulty: str = "intermediate"
    track_id: str | None = None


class SkillCreate(SkillBase):
    prerequisite_ids: list[int] = Field(default_factory=list)


class SpacedRepetitionResponse(BaseModel):
    id: int
    skill_id: int
    interval_days: int
    ease_factor: float
    repetitions: int
    last_reviewed_at: datetime | None = None
    next_due_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SkillResponse(SkillBase):
    id: int
    prerequisite_ids: list[int] = Field(default_factory=list)
    dependent_ids: list[int] = Field(default_factory=list)
    spaced_repetition: SpacedRepetitionResponse | None = None

    model_config = ConfigDict(from_attributes=True)


class SkillReviewRequest(BaseModel):
    quality: int = Field(..., ge=0, le=5, description="SM-2 quality score: 0 (complete blackout) to 5 (perfect recall)")
