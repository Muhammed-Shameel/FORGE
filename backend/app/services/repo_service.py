from __future__ import annotations

import ast
import fnmatch
import hashlib
import json
import logging
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.workspace import (
    WorkspaceAuditLog,
    WorkspaceFileCache,
    WorkspaceRegistration,
)
from app.schemas.workspace import (
    AstClassOut,
    AstFunctionOut,
    FileContentOut,
    GitDiffOut,
    GitStatusOut,
    NotebookCellOut,
    PythonAstSummary,
    SearchMatchOut,
    TreeNodeOut,
    WorkspaceExclusionsUpdate,
    WorkspaceOut,
)

logger = logging.getLogger(__name__)

DEFAULT_EXCLUDED_DIRS = [
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".idea",
    ".vscode",
    "datasets",
    "checkpoints",
]

DEFAULT_EXCLUDED_PATTERNS = [
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*credentials*",
    "*secret*",
    "*.pyc",
    "*.pyo",
    "*.so",
    "*.dll",
    "*.exe",
    "*.bin",
    "*.pt",
    "*.pth",
    "*.safetensors",
    "*.onnx",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
]

EXTENSION_LANG_MAP = {
    ".py": "python",
    ".ipynb": "notebook",
    ".md": "markdown",
    ".txt": "text",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".sql": "sql",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".html": "html",
    ".css": "css",
}


class WorkspaceError(ValueError):
    """Raised on invalid workspace operations."""


class WorkspaceSecurityError(PermissionError):
    """Raised when path traversal, symlink escape, or sensitive file access is attempted."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _loads_list(raw: str) -> list[str]:
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except json.JSONDecodeError:
        return []


def _dumps_list(items: list[str]) -> str:
    return json.dumps(items, ensure_ascii=False)


class RepoService:
    """Safe, read-only local repository inspection, AST analysis, search, and Git service."""

    def _audit(
        self,
        db: Session,
        workspace_id: int | None,
        action: str,
        target_path: str = "",
        details: str = "",
    ) -> None:
        db.add(
            WorkspaceAuditLog(
                workspace_id=workspace_id,
                action=action,
                target_path=target_path,
                details=details,
            )
        )
        db.commit()

    def _to_out(self, ws: WorkspaceRegistration) -> WorkspaceOut:
        return WorkspaceOut(
            id=ws.id,
            name=ws.name,
            root_path=ws.root_path,
            is_active=ws.is_active,
            excluded_dirs=_loads_list(ws.excluded_dirs_json),
            excluded_patterns=_loads_list(ws.excluded_patterns_json),
            max_file_bytes=ws.max_file_bytes,
            last_indexed_at=ws.last_indexed_at,
            created_at=ws.created_at,
        )

    def _get_ws(self, db: Session, workspace_id: int) -> WorkspaceRegistration:
        ws = db.get(WorkspaceRegistration, workspace_id)
        if ws is None:
            raise WorkspaceError(f"Workspace {workspace_id} not found.")
        return ws

    def get_active_workspace(self, db: Session) -> WorkspaceRegistration | None:
        return db.scalar(
            select(WorkspaceRegistration)
            .where(WorkspaceRegistration.is_active.is_(True))
            .order_by(WorkspaceRegistration.id.desc())
            .limit(1)
        )

    # --- Security & Path Validation ---

    def _is_excluded_name(self, name: str, patterns: list[str]) -> bool:
        lower = name.lower()
        return any(fnmatch.fnmatch(lower, pat.lower()) for pat in patterns)

    def _resolve_safe_path(
        self,
        db: Session,
        ws: WorkspaceRegistration,
        rel_path: str,
        must_exist: bool = True,
    ) -> Path:
        root = Path(ws.root_path).resolve()
        candidate = (root / rel_path).resolve()
        try:
            is_inside = candidate.is_relative_to(root)
        except AttributeError:
            is_inside = str(candidate).startswith(str(root))

        if not is_inside:
            self._audit(db, ws.id, "blocked_access", rel_path, "Path traversal or symlink escape blocked")
            raise WorkspaceSecurityError(f"Access denied outside workspace root: {rel_path}")

        excluded_dirs = set(d.lower() for d in _loads_list(ws.excluded_dirs_json))
        excluded_patterns = _loads_list(ws.excluded_patterns_json)

        rel_parts = candidate.relative_to(root).parts
        for part in rel_parts[:-1]:
            if part.lower() in excluded_dirs:
                self._audit(db, ws.id, "blocked_access", rel_path, f"Excluded directory: {part}")
                raise WorkspaceSecurityError(f"Access denied to excluded directory: {part}")

        if rel_parts and (
            rel_parts[-1].lower() in excluded_dirs
            or self._is_excluded_name(rel_parts[-1], excluded_patterns)
        ):
            self._audit(db, ws.id, "blocked_access", rel_path, "Sensitive or excluded file blocked")
            raise WorkspaceSecurityError(f"Access denied to sensitive/excluded file: {rel_parts[-1]}")

        if must_exist and not candidate.exists():
            raise WorkspaceError(f"Path does not exist: {rel_path}")
        return candidate

    # --- Workspace Registration ---

    def register_workspace(self, db: Session, name: str, root_path: str) -> WorkspaceOut:
        resolved = Path(root_path).expanduser().resolve()
        if not resolved.exists() or not resolved.is_dir():
            raise WorkspaceError(f"Directory does not exist: {root_path}")

        existing = db.scalar(
            select(WorkspaceRegistration).where(WorkspaceRegistration.root_path == str(resolved))
        )
        # Deactivate other workspaces
        for other in db.scalars(select(WorkspaceRegistration)).all():
            other.is_active = False

        if existing is not None:
            existing.name = name.strip()
            existing.is_active = True
            existing.last_indexed_at = _utc_now()
            db.commit()
            db.refresh(existing)
            self._audit(db, existing.id, "register", str(resolved), "Reactivated workspace")
            return self._to_out(existing)

        ws = WorkspaceRegistration(
            name=name.strip(),
            root_path=str(resolved),
            is_active=True,
            excluded_dirs_json=_dumps_list(DEFAULT_EXCLUDED_DIRS),
            excluded_patterns_json=_dumps_list(DEFAULT_EXCLUDED_PATTERNS),
            last_indexed_at=_utc_now(),
        )
        db.add(ws)
        db.commit()
        db.refresh(ws)
        self._audit(db, ws.id, "register", str(resolved), "Registered new workspace")
        return self._to_out(ws)

    def list_workspaces(self, db: Session) -> list[WorkspaceOut]:
        rows = list(db.scalars(select(WorkspaceRegistration).order_by(WorkspaceRegistration.id.desc())).all())
        return [self._to_out(r) for r in rows]

    def activate_workspace(self, db: Session, workspace_id: int) -> WorkspaceOut:
        target = self._get_ws(db, workspace_id)
        for ws in db.scalars(select(WorkspaceRegistration)).all():
            ws.is_active = ws.id == workspace_id
        db.commit()
        db.refresh(target)
        return self._to_out(target)

    def remove_workspace(self, db: Session, workspace_id: int) -> None:
        ws = self._get_ws(db, workspace_id)
        for cached in db.scalars(
            select(WorkspaceFileCache).where(WorkspaceFileCache.workspace_id == workspace_id)
        ).all():
            db.delete(cached)
        db.delete(ws)
        db.commit()

    def update_exclusions(
        self, db: Session, workspace_id: int, patch: WorkspaceExclusionsUpdate
    ) -> WorkspaceOut:
        ws = self._get_ws(db, workspace_id)
        if patch.excluded_dirs is not None:
            ws.excluded_dirs_json = _dumps_list(patch.excluded_dirs)
        if patch.excluded_patterns is not None:
            ws.excluded_patterns_json = _dumps_list(patch.excluded_patterns)
        if patch.max_file_bytes is not None:
            ws.max_file_bytes = patch.max_file_bytes
        db.commit()
        db.refresh(ws)
        return self._to_out(ws)

    # --- Directory Tree & File Reading ---

    def get_tree(self, db: Session, workspace_id: int, max_depth: int = 4) -> TreeNodeOut:
        ws = self._get_ws(db, workspace_id)
        root = Path(ws.root_path).resolve()
        excluded_dirs = {d.lower() for d in _loads_list(ws.excluded_dirs_json)}
        excluded_patterns = _loads_list(ws.excluded_patterns_json)

        def scan(directory: Path, depth: int) -> list[TreeNodeOut]:
            if depth > max_depth:
                return []
            nodes: list[TreeNodeOut] = []
            try:
                entries = sorted(directory.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
            except OSError:
                return []

            for entry in entries:
                # Skip symlinks escaping root
                try:
                    resolved_entry = entry.resolve()
                    if not resolved_entry.is_relative_to(root):
                        continue
                except OSError:
                    continue

                if entry.is_dir():
                    if entry.name.lower() in excluded_dirs:
                        continue
                    rel = entry.relative_to(root).as_posix()
                    nodes.append(
                        TreeNodeOut(
                            name=entry.name,
                            rel_path=rel,
                            is_dir=True,
                            children=scan(entry, depth + 1),
                        )
                    )
                else:
                    if self._is_excluded_name(entry.name, excluded_patterns):
                        continue
                    rel = entry.relative_to(root).as_posix()
                    try:
                        size = entry.stat().st_size
                    except OSError:
                        size = 0
                    nodes.append(
                        TreeNodeOut(name=entry.name, rel_path=rel, is_dir=False, size_bytes=size)
                    )
            return nodes

        ws.last_indexed_at = _utc_now()
        db.commit()
        return TreeNodeOut(name=ws.name, rel_path=".", is_dir=True, children=scan(root, 1))

    def analyze_python_ast(self, source: str) -> PythonAstSummary:
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            return PythonAstSummary(syntax_error=f"Line {exc.lineno}: {exc.msg}")

        imports: list[str] = []
        functions: list[AstFunctionOut] = []
        classes: list[AstClassOut] = []

        def extract_fn(node: ast.FunctionDef | ast.AsyncFunctionDef) -> AstFunctionOut:
            args = [a.arg for a in node.args.args]
            ret = ast.unparse(node.returns) if node.returns is not None else None
            return AstFunctionOut(
                name=node.name,
                args=args,
                return_annotation=ret,
                docstring=ast.get_docstring(node),
                line_start=node.lineno,
                line_end=node.end_lineno or node.lineno,
            )

        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                names = ", ".join(a.name for a in node.names)
                imports.append(f"from {mod} import {names}")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(extract_fn(node))
            elif isinstance(node, ast.ClassDef):
                bases = [ast.unparse(b) for b in node.bases]
                methods = [
                    extract_fn(item)
                    for item in node.body
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                ]
                classes.append(
                    AstClassOut(
                        name=node.name,
                        bases=bases,
                        docstring=ast.get_docstring(node),
                        methods=methods,
                        line_start=node.lineno,
                        line_end=node.end_lineno or node.lineno,
                    )
                )

        return PythonAstSummary(imports=imports, functions=functions, classes=classes)

    def read_file(self, db: Session, workspace_id: int, rel_path: str) -> FileContentOut:
        ws = self._get_ws(db, workspace_id)
        target = self._resolve_safe_path(db, ws, rel_path, must_exist=True)
        if not target.is_file():
            raise WorkspaceError(f"Not a file: {rel_path}")

        size_bytes = target.stat().st_size
        raw_bytes = target.read_bytes()
        if b"\x00" in raw_bytes[:8192]:
            raise WorkspaceError(f"Binary file cannot be displayed as text: {rel_path}")

        sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
        truncated = size_bytes > ws.max_file_bytes
        slice_bytes = raw_bytes[: ws.max_file_bytes]
        text = slice_bytes.decode("utf-8", errors="replace")
        lines = text.splitlines()

        ext = target.suffix.lower()
        language = EXTENSION_LANG_MAP.get(ext, "text")

        notebook_cells: list[NotebookCellOut] = []
        if ext == ".ipynb":
            try:
                nb = json.loads(text)
                for cell in nb.get("cells", []):
                    src = cell.get("source", [])
                    src_text = "".join(src) if isinstance(src, list) else str(src)
                    notebook_cells.append(
                        NotebookCellOut(cell_type=cell.get("cell_type", "code"), source=src_text)
                    )
            except json.JSONDecodeError:
                pass

        ast_summary: PythonAstSummary | None = None
        if ext == ".py" and not truncated:
            cached = db.scalar(
                select(WorkspaceFileCache).where(
                    WorkspaceFileCache.workspace_id == ws.id,
                    WorkspaceFileCache.rel_path == rel_path,
                )
            )
            if cached and cached.sha256_hash == sha256_hash:
                ast_summary = PythonAstSummary.model_validate_json(cached.ast_summary_json)
            else:
                ast_summary = self.analyze_python_ast(text)
                if cached is None:
                    db.add(
                        WorkspaceFileCache(
                            workspace_id=ws.id,
                            rel_path=rel_path,
                            sha256_hash=sha256_hash,
                            size_bytes=size_bytes,
                            ast_summary_json=ast_summary.model_dump_json(),
                        )
                    )
                else:
                    cached.sha256_hash = sha256_hash
                    cached.size_bytes = size_bytes
                    cached.ast_summary_json = ast_summary.model_dump_json()
                db.commit()

        self._audit(db, ws.id, "read_file", rel_path, f"{size_bytes} bytes")
        return FileContentOut(
            rel_path=rel_path,
            language=language,
            size_bytes=size_bytes,
            sha256_hash=sha256_hash,
            total_lines=len(lines),
            truncated=truncated,
            content=text,
            notebook_cells=notebook_cells,
            ast_summary=ast_summary,
        )

    def write_file(self, db: Session, workspace_id: int, rel_path: str, content: str) -> FileContentOut:
        ws = self._get_ws(db, workspace_id)
        target = self._resolve_safe_path(db, ws, rel_path, must_exist=False)

        if target.name == ".forge_project.json":
            self._audit(db, ws.id, "blocked_readonly_write", rel_path, "Attempted write to .forge_project.json")
            raise WorkspaceSecurityError("FORGE project metadata file is read-only.")

        if len(content.encode("utf-8")) > ws.max_file_bytes:
            self._audit(db, ws.id, "blocked_oversized_write", rel_path, f"Exceeded {ws.max_file_bytes} bytes")
            raise WorkspaceError(f"File content exceeds max size limit ({ws.max_file_bytes} bytes).")

        if target.exists() and target.is_dir():
            raise WorkspaceError(f"Cannot overwrite a directory with a file: {rel_path}")

        try:
            # Ensure parent directories exist
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        except Exception as exc:
            self._audit(db, ws.id, "write_error", rel_path, str(exc))
            raise WorkspaceError(f"Failed to write file {rel_path}: {str(exc)}")

        self._audit(db, ws.id, "write_file", rel_path, f"{len(content)} chars")
        # Reuse read_file to return consistent schema + handle AST/SHA updates
        return self.read_file(db, workspace_id, rel_path)

    # --- Local Code Search ---

    def search_code(
        self,
        db: Session,
        workspace_id: int,
        query: str,
        max_results: int = 40,
    ) -> list[SearchMatchOut]:
        ws = self._get_ws(db, workspace_id)
        q = query.strip()
        if not q:
            return []

        root = Path(ws.root_path).resolve()
        excluded_dirs = {d.lower() for d in _loads_list(ws.excluded_dirs_json)}
        excluded_patterns = _loads_list(ws.excluded_patterns_json)
        q_lower = q.lower()
        matches: list[SearchMatchOut] = []

        for path in root.rglob("*"):
            if len(matches) >= max_results:
                break
            try:
                resolved = path.resolve()
                if not resolved.is_relative_to(root) or not path.is_file():
                    continue
                rel_parts = resolved.relative_to(root).parts
            except OSError:
                continue

            if any(part.lower() in excluded_dirs for part in rel_parts[:-1]):
                continue
            if self._is_excluded_name(path.name, excluded_patterns):
                continue
            if path.stat().st_size > ws.max_file_bytes:
                continue

            try:
                raw = path.read_bytes()
                if b"\x00" in raw[:4096]:
                    continue
                lines = raw.decode("utf-8", errors="replace").splitlines()
            except OSError:
                continue

            rel_str = resolved.relative_to(root).as_posix()
            for idx, line in enumerate(lines):
                if q_lower in line.lower():
                    matches.append(
                        SearchMatchOut(
                            rel_path=rel_str,
                            line_number=idx + 1,
                            line_text=line[:300],
                            context_before=lines[max(0, idx - 2) : idx],
                            context_after=lines[idx + 1 : min(len(lines), idx + 3)],
                        )
                    )
                    if len(matches) >= max_results:
                        break

        self._audit(db, ws.id, "search", q, f"{len(matches)} matches")
        return matches

    # --- Read-Only Git Integration ---

    def _run_git(self, root: Path, args: list[str]) -> tuple[int, str, str]:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(root),
            shell=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return proc.returncode, proc.stdout, proc.stderr

    def get_git_status(self, db: Session, workspace_id: int) -> GitStatusOut:
        ws = self._get_ws(db, workspace_id)
        root = Path(ws.root_path).resolve()

        code, out, _ = self._run_git(root, ["rev-parse", "--is-inside-work-tree"])
        if code != 0 or out.strip() != "true":
            return GitStatusOut(is_git_repo=False)

        _, branch_out, _ = self._run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"])
        _, status_out, _ = self._run_git(root, ["status", "--porcelain"])
        _, log_out, _ = self._run_git(root, ["log", "-n", "10", "--oneline"])

        staged: list[str] = []
        modified: list[str] = []
        untracked: list[str] = []
        for line in status_out.splitlines():
            if len(line) < 4:
                continue
            x, y, fname = line[0], line[1], line[3:]
            if x == "?" and y == "?":
                untracked.append(fname)
            else:
                if x not in (" ", "?"):
                    staged.append(fname)
                if y not in (" ", "?"):
                    modified.append(fname)

        self._audit(db, ws.id, "git_status", ".", f"branch={branch_out.strip()}")
        return GitStatusOut(
            is_git_repo=True,
            branch=branch_out.strip(),
            staged=staged,
            modified=modified,
            untracked=untracked,
            recent_commits=[c for c in log_out.splitlines() if c.strip()],
        )

    def get_git_diff(
        self, db: Session, workspace_id: int, rel_path: str | None = None
    ) -> GitDiffOut:
        ws = self._get_ws(db, workspace_id)
        root = Path(ws.root_path).resolve()

        code, out, _ = self._run_git(root, ["rev-parse", "--is-inside-work-tree"])
        if code != 0 or out.strip() != "true":
            return GitDiffOut(is_git_repo=False, rel_path=rel_path, diff_text="")

        args = ["diff", "HEAD"]
        if rel_path:
            self._resolve_safe_path(db, ws, rel_path, must_exist=False)
            args.extend(["--", rel_path])

        _, diff_out, _ = self._run_git(root, args)
        if not diff_out.strip():
            # Also check unstaged diff if HEAD doesn't exist yet (initial commit)
            fallback_args = ["diff"] + (["--", rel_path] if rel_path else [])
            _, diff_out, _ = self._run_git(root, fallback_args)

        self._audit(db, ws.id, "git_diff", rel_path or ".", f"{len(diff_out)} chars")
        return GitDiffOut(
            is_git_repo=True,
            rel_path=rel_path,
            diff_text=diff_out[:30000],
        )
