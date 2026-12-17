# Project State

- **Current Phase**: PHASE 6 — Engineering Workspace, Starter Codebases, VS Code Integration & Product Redesign (Complete)
- **Last Verified Milestone**: Phase 5 + Phase 6 backend (`pytest`), frontend (`tsc -b && vite build`).

## Implemented & Verified
- **Phase 1–5**: FastAPI, SQLite, Gemini, Mentor, Memory, Tasks, Workspaces, Repository Intelligence, Skill Dependency Graph & Spaced Repetition.
- **Phase 6 — Starter Repository System (`backend/app/starter_templates/`, `backend/app/services/starter_repo_service.py`)**:
  - Modular starter project templates (`data_leakage_churn`, `slow_inference_pipeline`, `missing_value_imputer`, `python_etl_testing`, `pytorch_training_bug`, `rag_chunking_eval`) validated for path safety, size limits, secret exclusion, and Python syntax (`ast.parse`).
  - `FORGE_WORKSPACE/` (`assignments/<TICKET_KEY>/`, `templates/`, `shared/`) with automatic `git init` + initial commit and strict preservation of existing learner edits.
- **Phase 6 — VS Code Integration & Built-in Monaco Editor (`backend/app/services/vscode_service.py`, `frontend/src/components/CodeEditorPanel.tsx`)**:
  - Safe VS Code detection (`preference` -> `settings` -> standard Windows install paths -> `PATH`), user-configurable path in Settings, and `shell=False` launch restricted to registered/FORGE-managed workspaces.
  - Built-in `@monaco-editor/react` editor with `PUT /api/workspace/{id}/file` saving, unsaved-change indicator, Ctrl+S shortcut, and read-only protection for `.forge_project.json`, notebooks, and truncated files.
- **Phase 6 — Guided Workflow, Controlled Test Execution & UI Redesign (`backend/app/services/task_service.py`, `frontend/src/pages/Dashboard.tsx`, `frontend/src/pages/MentorWorkspace.tsx`)**:
  - Deterministic 7-stage `next_action` derivation from real database state.
  - `POST /api/tasks/{id}/start-working` and `POST /api/tasks/{id}/run-tests` (explicit learner-triggered `pytest` with timeout and output limits).
  - Redesigned Engineering Home (`Dashboard.tsx`) centered on "What should I work on next?" and continuous 3-panel Engineering Workspace (`MentorWorkspace.tsx`) with persistent bottom status bar.
