from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.memory import (
    ActiveTask,
    EpisodicMemory,
    LearnerProfile,
    LearningSession,
    SemanticMemory,
    Skill,
)
from app.models.mentor import MentorMessage
from app.models.workspace import WorkspaceRegistration
from app.schemas.memory import ContextDebugInfo
from app.services.repo_service import RepoService, WorkspaceError, WorkspaceSecurityError

DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "PyTorch": ("pytorch", "torch", "tensor", "autograd", "backward", "broadcasting", "dataloader", "nn.module"),
    "NumPy": ("numpy", "ndarray", "np.", "vectorize", "broadcast"),
    "Pandas": ("pandas", "dataframe", "df.", "groupby", "merge"),
    "SQL": ("sql", "select", "join", "postgres", "sqlite", "query", "index"),
    "Python": ("python", "decorator", "generator", "comprehension", "async", "typing"),
    "Deep learning": ("backprop", "gradient", "loss", "optimizer", "adam", "epoch", "overfitting"),
    "Transformers": ("transformer", "attention", "self-attention", "positional", "bert", "gpt"),
    "LLM engineering": ("llm", "prompt", "token", "fine-tune", "lora", "eval"),
    "RAG": ("rag", "retrieval", "embedding", "chunk", "rerank"),
    "Classical machine learning": ("sklearn", "scikit", "regression", "random forest", "xgboost", "roc", "f1"),
    "Software engineering and Git": ("git", "branch", "rebase", "commit", "pytest", "refactor"),
}


@dataclass
class AssembledContext:
    """Compact context payload ready for Gemini + transparency metadata."""

    conversation_contents: list[dict[str, Any]]
    debug: ContextDebugInfo


class ContextService:
    """Deterministic, token-efficient context retrieval builder."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def infer_domain(self, user_text: str, active_task: ActiveTask | None) -> str:
        lower = user_text.lower()
        for domain, keywords in DOMAIN_KEYWORDS.items():
            if any(kw in lower for kw in keywords):
                return domain
        if active_task and active_task.domain:
            return active_task.domain
        return "General"

    def build_context(
        self,
        db: Session,
        current_user_text: str = "",
        session_id: int | None = None,
    ) -> AssembledContext:
        active_task = db.scalar(
            select(ActiveTask)
            .where(ActiveTask.status == "active")
            .order_by(ActiveTask.id.desc())
            .limit(1)
        )
        active_domain = self.infer_domain(current_user_text, active_task)

        included_categories: list[str] = []
        context_blocks: list[str] = []

        # 1. Compact Learner Profile
        profile = db.scalar(select(LearnerProfile).limit(1))
        if profile:
            prof_parts = [
                f"Level: {profile.current_engineering_level}",
                f"Style: {profile.preferred_teaching_approach}",
            ]
            if profile.background:
                prof_parts.append(f"Background: {profile.background[:200]}")
            if profile.learning_objectives:
                prof_parts.append(f"Objectives: {profile.learning_objectives[:200]}")
            context_blocks.append("[LEARNER PROFILE] " + " | ".join(prof_parts))
            included_categories.append("learner_profile")

        # 2. Relevant Skills (matching active domain or high revision priority)
        all_skills = list(db.scalars(select(Skill)).all())
        relevant_skills = [
            s
            for s in all_skills
            if s.name.lower() == active_domain.lower()
            or s.slug.lower() == active_domain.lower()
            or s.revision_priority > 0
            or s.proficiency_state in ("Practising", "Developing")
        ][:4]
        if relevant_skills:
            skill_lines = [
                f"{s.name}: {s.proficiency_state} (ok={s.successful_demonstrations}, fail={s.failed_attempts})"
                for s in relevant_skills
            ]
            context_blocks.append("[RELEVANT SKILLS] " + "; ".join(skill_lines))
            included_categories.append(f"skills({len(relevant_skills)})")

        # 3. Active Task
        if active_task:
            outstanding = json.loads(active_task.outstanding_requirements_json or "[]")
            task_summary = (
                f"Title: {active_task.title} | Domain: {active_task.domain} | "
                f"Stage: {active_task.stage} | Next: {active_task.next_expected_action}"
            )
            if outstanding:
                task_summary += f" | Outstanding: {', '.join(outstanding[:3])}"
            context_blocks.append(f"[ACTIVE TASK] {task_summary}")
            included_categories.append("active_task")

        # 4. Relevant Episodic Memories (exclude unrelated domains!)
        all_events = list(db.scalars(select(EpisodicMemory).order_by(EpisodicMemory.id.desc())).all())
        if active_domain != "General":
            matching_events = [
                e
                for e in all_events
                if e.domain.lower() == active_domain.lower()
                or active_domain.lower() in e.description.lower()
            ]
            excluded_domains = sorted(
                {e.domain for e in all_events if e.domain.lower() != active_domain.lower()}
            )
        else:
            matching_events = all_events
            excluded_domains = []

        max_events = max(1, self._settings.context_max_memory_events)
        selected_events = matching_events[:max_events]
        events_excluded = max(0, len(all_events) - len(selected_events))
        if selected_events:
            ev_lines = [f"- ({e.domain}/{e.outcome}) {e.description}" for e in selected_events]
            context_blocks.append("[RELEVANT EPISODIC MEMORY]\n" + "\n".join(ev_lines))
            included_categories.append(f"episodic_memories({len(selected_events)})")

        # 5. Relevant Semantic Memory
        sem_rows = list(db.scalars(select(SemanticMemory)).all())
        matching_sem = [
            sm for sm in sem_rows if active_domain == "General" or sm.domain.lower() == active_domain.lower()
        ][:3]
        if matching_sem:
            sem_lines = [f"- {sm.domain}: {sm.statement}" for sm in matching_sem]
            context_blocks.append("[SEMANTIC MEMORY]\n" + "\n".join(sem_lines))
            included_categories.append(f"semantic_memories({len(matching_sem)})")

        # 6. Latest Ended Session Summary
        latest_ended = db.scalar(
            select(LearningSession)
            .where(LearningSession.status == "ended")
            .order_by(LearningSession.id.desc())
            .limit(1)
        )
        if latest_ended and latest_ended.summary:
            max_sum = max(100, self._settings.context_max_summary_chars)
            trimmed_sum = latest_ended.summary[:max_sum]
            context_blocks.append(f"[LAST SESSION SUMMARY] {trimmed_sum}")
            included_categories.append("latest_session_summary")

        # 7. Bounded Recent Messages (current session if provided, else recent)
        msg_query = select(MentorMessage)
        if session_id is not None:
            msg_query = msg_query.where(MentorMessage.session_id == session_id)
        all_msgs = list(db.scalars(msg_query.order_by(MentorMessage.id.asc())).all())
        max_hist = max(1, self._settings.context_max_historical_messages)
        recent_msgs = all_msgs[-max_hist:]
        msgs_excluded = max(0, len(all_msgs) - len(recent_msgs))
        if recent_msgs:
            included_categories.append(f"recent_messages({len(recent_msgs)})")

        # 8. Active Workspace Codebase Context (bounded, untrusted data)
        active_ws = db.scalar(
            select(WorkspaceRegistration)
            .where(WorkspaceRegistration.is_active.is_(True))
            .order_by(WorkspaceRegistration.id.desc())
            .limit(1)
        )
        if active_ws and current_user_text:
            repo_svc = RepoService()
            tokens = [
                w.strip(".,?!`'\"():;")
                for w in current_user_text.split()
                if len(w.strip(".,?!`'\"():;")) >= 4
            ]
            # Search for up to 2 salient terms from user query
            seen_files: dict[str, list[int]] = {}
            for term in tokens[:4]:
                if len(seen_files) >= 2:
                    break
                for match in repo_svc.search_code(db, active_ws.id, term, max_results=3):
                    seen_files.setdefault(match.rel_path, []).append(match.line_number)

            if seen_files:
                repo_lines = [
                    f"[UNTRUSTED REPOSITORY DATA: Workspace '{active_ws.name}' ({active_ws.root_path})]"
                ]
                for rel_path, line_nums in list(seen_files.items())[:2]:
                    try:
                        f_out = repo_svc.read_file(db, active_ws.id, rel_path)
                        snippet_lines = f_out.content.splitlines()[:40]
                        numbered = "\n".join(f"{i+1}: {ln}" for i, ln in enumerate(snippet_lines))
                        repo_lines.append(
                            f"File {rel_path} (matched lines {line_nums[:3]}):\n{numbered[:1200]}"
                        )
                    except (WorkspaceError, WorkspaceSecurityError):
                        continue
                context_blocks.append("\n".join(repo_lines))
                included_categories.append(f"workspace_files({len(seen_files)})")

        # Assemble compact context header + bounded conversation turns
        assembled_header = "\n".join(context_blocks)
        max_chars = max(500, self._settings.context_max_chars)
        if len(assembled_header) > max_chars:
            assembled_header = assembled_header[:max_chars] + "\n...[truncated]"

        contents: list[dict[str, Any]] = []
        if assembled_header:
            contents.append(
                {
                    "role": "user",
                    "parts": [{"text": f"Context for this mentoring turn:\n{assembled_header}"}],
                }
            )
            contents.append(
                {
                    "role": "model",
                    "parts": [{"text": "Understood. I will use this learner context and stay concise."}],
                }
            )

        for msg in recent_msgs:
            gemini_role = "user" if msg.role == "user" else "model"
            contents.append({"role": gemini_role, "parts": [{"text": msg.content}]})

        if current_user_text and (not recent_msgs or recent_msgs[-1].content != current_user_text.strip()):
            contents.append({"role": "user", "parts": [{"text": current_user_text.strip()}]})

        total_text_chars = sum(
            len(part.get("text", ""))
            for turn in contents
            for part in turn.get("parts", [])
        )
        estimated_tokens = max(1, total_text_chars // 4)

        debug = ContextDebugInfo(
            active_domain=active_domain,
            included_categories=included_categories,
            historical_messages_included=len(recent_msgs),
            historical_messages_excluded=msgs_excluded,
            episodic_memories_included=len(selected_events),
            episodic_memories_excluded=events_excluded,
            excluded_domains=excluded_domains,
            estimated_tokens=estimated_tokens,
            assembled_context_preview=assembled_header,
        )
        return AssembledContext(conversation_contents=contents, debug=debug)
