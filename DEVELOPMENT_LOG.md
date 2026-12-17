# Development Log

## 2026-12-16 — Phase 0–3
- Built FORGE foundation (FastAPI, SQLite, GeminiService, React/Vite/TS/Tailwind), Persistent Memory & Session Continuity (`18/18` pytest), and Engineering Task Engine (`24/24` pytest).

## 2026-12-16 — Phase 4: Engineering Workspace, Repository Intelligence & Live Launch
- Added `WorkspaceRegistration`, `WorkspaceFileCache`, `WorkspaceAuditLog` in `backend/app/models/workspace.py`.
- Implemented `RepoService` (`backend/app/services/repo_service.py`) with path-traversal/symlink-escape blocking, sensitive file exclusions, SHA-256 cache invalidation, Python `ast` parsing, `.ipynb` cell extraction, local code search, and read-only Git status/diff (`shell=False`).
- Extended `ContextService` with bounded, untrusted-data-marked active workspace context retrieval.
- Added `/api/workspace/*` routes (`backend/app/api/routes/workspace.py`) including repository-aware `POST /api/workspace/{id}/review`.
- Upgraded `frontend/src/pages/MentorWorkspace.tsx` to a collapsible 3-panel Engineering Workspace.
- Verified with `pytest -v` (31/31 passed) and `npm run build` (`tsc -b && vite build` passed).
- Launched FastAPI backend (`http://127.0.0.1:8000`) and Vite frontend (`http://localhost:5173`) as persistent local daemon processes.

## 2026-12-17 — Phase 5 & Phase 6: Starter Codebases, VS Code Integration & Product Redesign
- Added `backend/app/starter_templates/` (`base.py`, `catalog.py`) and `StarterRepoService` (`backend/app/services/starter_repo_service.py`) managing `FORGE_WORKSPACE/assignments/<TICKET_KEY>/` with automatic `git init` and learner-edit preservation.
- Added `backend/app/services/vscode_service.py` and `AppPreference` model for safe, optional VS Code detection, configuration, and `shell=False` launching.
- Added `PUT /api/workspace/{id}/file`, `GET/PUT /api/workspace/vscode/*`, `POST /api/workspace/{id}/open-vscode`, `POST /api/tasks/{id}/start-working`, and `POST /api/tasks/{id}/run-tests`.
- Implemented deterministic 7-stage `next_action` derivation in `TaskService._derive_next_action`.
- Installed `@monaco-editor/react` and built `CodeEditorPanel.tsx`, redesigned `Dashboard.tsx` ("Engineering Home"), `MentorWorkspace.tsx` (3-panel Engineering Workspace + persistent bottom status bar), and `SettingsPage.tsx` (VS Code path config).
