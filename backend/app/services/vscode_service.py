from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.workspace import AppPreference, WorkspaceAuditLog, WorkspaceRegistration
from app.services.repo_service import WorkspaceSecurityError

logger = logging.getLogger(__name__)

VSCODE_PREF_KEY = "vscode_executable_path"


@dataclass
class VSCodeStatus:
    available: bool
    executable_path: str | None
    configured_path: str
    source: str  # "preference" | "settings" | "path" | "standard_install" | "not_found"
    message: str


@dataclass
class VSCodeOpenResult:
    opened: bool
    workspace_path: str
    executable_path: str | None
    message: str


def _is_allowed_vscode_binary(candidate: Path) -> bool:
    """Verify candidate exists, is a file, and looks like a VS Code executable."""
    if not candidate.exists() or not candidate.is_file():
        return False
    name = candidate.name.lower()
    return name in {"code", "code.exe", "code.cmd", "code-insiders", "code-insiders.exe", "code-insiders.cmd"}


def get_configured_vscode_path(db: Session, settings: Settings) -> str:
    pref = db.get(AppPreference, VSCODE_PREF_KEY)
    if pref and pref.value.strip():
        return pref.value.strip()
    return (settings.vscode_path or "").strip()


def set_configured_vscode_path(db: Session, executable_path: str) -> str:
    cleaned = executable_path.strip()
    if cleaned:
        candidate = Path(cleaned)
        if not _is_allowed_vscode_binary(candidate):
            raise ValueError(
                "Configured path must point to an existing VS Code executable (e.g. Code.exe or code)."
            )
    pref = db.get(AppPreference, VSCODE_PREF_KEY)
    if pref is None:
        pref = AppPreference(key=VSCODE_PREF_KEY, value=cleaned)
        db.add(pref)
    else:
        pref.value = cleaned
    db.commit()
    return cleaned


def detect_vscode(db: Session, settings: Settings) -> VSCodeStatus:
    """Safely detect local VS Code installation without assuming a hardcoded path."""
    pref = db.get(AppPreference, VSCODE_PREF_KEY)
    configured = pref.value.strip() if pref and pref.value else ""
    if configured:
        cand = Path(configured)
        if _is_allowed_vscode_binary(cand):
            return VSCodeStatus(
                available=True,
                executable_path=str(cand),
                configured_path=configured,
                source="preference",
                message="VS Code detected from user configuration.",
            )
        return VSCodeStatus(
            available=False,
            executable_path=None,
            configured_path=configured,
            source="not_found",
            message=f"Configured VS Code path was not found or invalid: {configured}",
        )

    if settings.vscode_path.strip():
        cand = Path(settings.vscode_path.strip())
        if _is_allowed_vscode_binary(cand):
            return VSCodeStatus(
                available=True,
                executable_path=str(cand),
                configured_path=settings.vscode_path.strip(),
                source="settings",
                message="VS Code detected from environment settings.",
            )

    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        candidates = [
            Path(local_app_data) / "Programs" / "Microsoft VS Code" / "Code.exe" if local_app_data else None,
            Path("C:/Program Files/Microsoft VS Code/Code.exe"),
            Path("C:/Program Files (x86)/Microsoft VS Code/Code.exe"),
        ]
        for cand in candidates:
            if cand and _is_allowed_vscode_binary(cand):
                return VSCodeStatus(
                    available=True,
                    executable_path=str(cand),
                    configured_path="",
                    source="standard_install",
                    message="VS Code detected in standard Windows installation directory.",
                )

    for cmd in ("code", "code.cmd"):
        found = shutil.which(cmd)
        if found:
            cand = Path(found)
            if _is_allowed_vscode_binary(cand):
                return VSCodeStatus(
                    available=True,
                    executable_path=str(cand),
                    configured_path="",
                    source="path",
                    message="VS Code CLI ('code') detected on PATH.",
                )

    return VSCodeStatus(
        available=False,
        executable_path=None,
        configured_path=configured,
        source="not_found",
        message="VS Code executable not found. You can configure its path in Settings or use the built-in editor.",
    )


def open_workspace_in_vscode(
    db: Session,
    settings: Settings,
    workspace_path: str,
) -> VSCodeOpenResult:
    """Validate workspace_path is registered/FORGE-managed and open it in VS Code."""
    resolved_target = Path(workspace_path).resolve()
    if not resolved_target.exists() or not resolved_target.is_dir():
        raise WorkspaceSecurityError(f"Workspace directory does not exist: {workspace_path}")

    # Security check: only allow registered workspaces or FORGE_WORKSPACE/assignments/*
    assignments_root = (Path(settings.forge_workspace_dir).resolve() / "assignments").resolve()
    registered = db.execute(select(WorkspaceRegistration)).scalars().all()
    is_registered = any(Path(ws.root_path).resolve() == resolved_target for ws in registered)
    is_forge_managed = resolved_target.is_relative_to(assignments_root) and resolved_target != assignments_root

    if not (is_registered or is_forge_managed):
        db.add(
            WorkspaceAuditLog(
                workspace_id=None,
                action="blocked_vscode_open",
                target_path=str(resolved_target),
                details="Attempted to open unregistered directory in VS Code.",
            )
        )
        db.commit()
        raise WorkspaceSecurityError("Only registered or FORGE-managed assignment workspaces can be opened in VS Code.")

    status_info = detect_vscode(db, settings)
    if not status_info.available or not status_info.executable_path:
        return VSCodeOpenResult(
            opened=False,
            workspace_path=str(resolved_target),
            executable_path=None,
            message=status_info.message,
        )

    try:
        subprocess.Popen(
            [status_info.executable_path, str(resolved_target)],
            shell=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        logger.warning("Failed to launch VS Code: %s", exc)
        return VSCodeOpenResult(
            opened=False,
            workspace_path=str(resolved_target),
            executable_path=status_info.executable_path,
            message=f"Could not launch VS Code: {exc}",
        )

    db.add(
        WorkspaceAuditLog(
            workspace_id=None,
            action="open_vscode",
            target_path=str(resolved_target),
            details=f"Opened in VS Code ({status_info.source})",
        )
    )
    db.commit()
    return VSCodeOpenResult(
        opened=True,
        workspace_path=str(resolved_target),
        executable_path=status_info.executable_path,
        message=f"Opened {resolved_target.name} in VS Code.",
    )
