from __future__ import annotations

from datetime import datetime
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, Table
from sqlalchemy.orm import relationship

from app.db.base import Base
from app.models.memory import Skill


skill_prerequisites = Table(
    "skill_prerequisites",
    Base.metadata,
    Column("skill_id", Integer, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True),
    Column("prerequisite_id", Integer, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True),
)


class SkillSpacedRepetition(Base):
    __tablename__ = "skill_spaced_repetition"

    id = Column(Integer, primary_key=True, index=True)
    skill_id = Column(Integer, ForeignKey("skills.id", ondelete="CASCADE"), unique=True, nullable=False)
    interval_days = Column(Integer, default=1, nullable=False)
    ease_factor = Column(Float, default=2.5, nullable=False)
    repetitions = Column(Integer, default=0, nullable=False)
    last_reviewed_at = Column(DateTime, nullable=True)
    next_due_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    skill = relationship("Skill", backref="spaced_repetition")
