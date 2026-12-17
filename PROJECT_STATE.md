# Project State

- **Current Phase**: PHASE 4 — Engineering Workspace, Repository Intelligence & Live Application Launch (Complete & Verified)
- **Last Verified Milestone**: Phase 4 backend (`pytest`: 31/31 passed), frontend (`tsc -b && vite build`: passed), and live local servers verified (`http://127.0.0.1:8000` & `http://localhost:5173`).

## Implemented & Verified
- **Phase 1–3**: FastAPI, SQLite, `GeminiService`, `MentorService`, `MemoryService`, `ContextService`, `SessionService`, `TaskService`, Curriculum (Tracks A–H), Task Board UI, Profile & Journal UIs.
- **Phase 4 Workspace & Repository Intelligence (`backend/app/models/workspace.py`, `services/repo_service.py`, `api/routes/workspace.py`)**:
  - `WorkspaceRegistration`, `WorkspaceFileCache` (SHA-256 hash invalidation + AST cache), `WorkspaceAuditLog`.
  - Strict read-only path traversal & symlink-escape protection; configurable exclusions for `.env`, `.env.*`, `*.key`, `*.pem`, `*credentials*`, `.git`, `.venv`, `node_modules`, `__pycache__`, etc.
  - Directory tree explorer, line-numbered file viewer, binary/size-limit protection, `.ipynb` code/markdown cell extraction (no execution).
  - Python `ast` inspection (imports, functions, classes, methods, docstrings, line numbers, graceful `SyntaxError` handling).
  - Local code search with surrounding context lines.
  - Safe read-only Git inspection (`shell=False` subprocesses): branch, status, recent commits, and `git diff`.
  - `ContextService` integration: searches active workspace and injects bounded, `[UNTRUSTED REPOSITORY DATA]` snippets with file paths and line numbers.
  - Repository-aware code review endpoint (`POST /api/workspace/{id}/review`).
- **Frontend (`frontend/src/pages/MentorWorkspace.tsx`)**:
  - Collapsible 3-panel Engineering Workspace (Left: Workspaces/Tree/Search/Git; Center: Code Viewer/AST/Notebook/Git Diff; Right: Mentor Chat/Context Transparency/Code Review).

## Next Phase
- **PHASE 5 — Advanced Training** (see `NEXT_STEPS.md`).
