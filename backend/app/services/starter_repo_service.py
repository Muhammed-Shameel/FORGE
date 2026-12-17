from __future__ import annotations

import json
import logging
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.tasks import EngineeringTask
from app.models.workspace import WorkspaceRegistration
from app.services.repo_service import RepoService, WorkspaceSecurityError
from app.starter_templates import (
    StarterTemplate,
    get_template,
    select_template_for_task,
    validate_project_files,
)

logger = logging.getLogger(__name__)

_TICKET_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{2,32}$")


class StarterRepoService:
    """Manages FORGE-managed starter assignment repositories and ticket-workspace links."""

    def __init__(self, settings: Settings, repo_service: RepoService) -> None:
        self.settings = settings
        self.repo_service = repo_service

    @property
    def workspace_root(self) -> Path:
        return Path(self.settings.forge_workspace_dir).resolve()

    @property
    def assignments_root(self) -> Path:
        return (self.workspace_root / "assignments").resolve()

    def ensure_forge_directories(self) -> None:
        """Create FORGE_WORKSPACE/assignments, templates, and shared directories."""
        for sub in ("assignments", "templates", "shared"):
            (self.workspace_root / sub).mkdir(parents=True, exist_ok=True)

    def _safe_assignment_dir(self, ticket_key: str) -> Path:
        if not _TICKET_KEY_RE.match(ticket_key):
            raise WorkspaceSecurityError(f"Invalid ticket key for workspace directory: {ticket_key}")
        self.ensure_forge_directories()
        target = (self.assignments_root / ticket_key).resolve()
        if not target.is_relative_to(self.assignments_root):
            raise WorkspaceSecurityError("Assignment workspace path escaped FORGE_WORKSPACE/assignments.")
        return target

    def _init_git_repo(self, repo_dir: Path) -> None:
        """Initialize a local git repo with an initial commit so git diff tracks learner edits."""
        try:
            subprocess.run(
                ["git", "init"],
                cwd=str(repo_dir),
                capture_output=True,
                text=True,
                shell=False,
                timeout=10,
                check=False,
            )
            subprocess.run(
                ["git", "add", "-A"],
                cwd=str(repo_dir),
                capture_output=True,
                text=True,
                shell=False,
                timeout=10,
                check=False,
            )
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=FORGE Mentor",
                    "-c",
                    "user.email=forge@local",
                    "commit",
                    "-m",
                    "chore: initialize starter assignment",
                ],
                cwd=str(repo_dir),
                capture_output=True,
                text=True,
                shell=False,
                timeout=10,
                check=False,
            )
        except Exception as exc:
            logger.warning("Optional git init failed for %s: %s", repo_dir, exc)

    def ensure_assignment_workspace(
        self,
        db: Session,
        task: EngineeringTask,
    ) -> WorkspaceRegistration:
        """Create (if absent) and register the starter repository for an engineering task.

        Never overwrites existing learner files if the assignment directory already exists.
        """
        target_dir = self._safe_assignment_dir(task.ticket_key)

        template: StarterTemplate | None = None
        if task.starter_template_slug:
            template = get_template(task.starter_template_slug)
        if template is None:
            template = select_template_for_task(
                topic_slug=task.topic_slug,
                technical_domain=task.technical_domain,
                assignment_category=task.assignment_category,
            )

        existing_files = list(target_dir.iterdir()) if target_dir.exists() else []
        if not existing_files:
            validate_project_files(template.files)
            target_dir.mkdir(parents=True, exist_ok=True)
            for tf in template.files:
                dest = (target_dir / tf.rel_path).resolve()
                if not dest.is_relative_to(target_dir):
                    raise WorkspaceSecurityError(f"Template path escaped target directory: {tf.rel_path}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(tf.content, encoding="utf-8")

            marker = {
                "ticket_key": task.ticket_key,
                "template_slug": template.slug,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            (target_dir / ".forge_project.json").write_text(
                json.dumps(marker, indent=2), encoding="utf-8"
            )
            self._init_git_repo(target_dir)

        # Register or fetch WorkspaceRegistration
        ws = db.execute(
            select(WorkspaceRegistration).where(WorkspaceRegistration.root_path == str(target_dir))
        ).scalar_one_or_none()

        if ws is None:
            ws_out = self.repo_service.register_workspace(
                db,
                name=f"{task.ticket_key} · {template.name}",
                root_path=str(target_dir),
            )
            ws = db.get(WorkspaceRegistration, ws_out.id)
        else:
            self.repo_service.activate_workspace(db, ws.id)

        assert ws is not None
        task.workspace_id = ws.id
        task.workspace_path = ws.root_path
        if not task.starter_template_slug:
            task.starter_template_slug = template.slug
        if not task.assignment_category:
            task.assignment_category = template.category
        if not task.run_instructions:
            task.run_instructions = template.run_instructions
        try:
            existing_rel = json.loads(task.relevant_files_json or "[]")
        except json.JSONDecodeError:
            existing_rel = []
        if not existing_rel:
            task.relevant_files_json = json.dumps(list(template.relevant_files))

        db.commit()
        db.refresh(task)
        return ws
