# Architectural Decisions Log

## ADR-001: Python Virtual Environment Compatibility
- **Context**: `py -0` listed Python 3.13 in the Windows registry, but the `C:\Python313\python.exe` binary was absent on disk; `C:\Python310\python.exe` (Python 3.10.11) is installed and working.
- **Decision**: Create `backend/.venv` using Python 3.10.11 and use `from __future__ import annotations` throughout `backend/app/` and `backend/tests/`.
- **Consequences**: Runs cleanly on Python 3.10.11 locally while remaining 100% compatible with Python 3.12+ environments.

## ADR-002: Google Gen AI SDK (`google-genai`)
- **Context**: Need a supported, lightweight Python SDK for Gemini API calls with structured JSON output and token usage metadata.
- **Decision**: Use the official `google-genai` SDK (`from google import genai`) rather than the deprecated `google-generativeai` package.
- **Consequences**: Clean client initialization (`genai.Client(api_key=...)`), native `response_schema` / JSON mode support, and `usage_metadata` access.

## ADR-003: Single Mentor Orchestrator for Phase 1
- **Context**: Multi-agent architectures increase token cost, latency, and debugging complexity.
- **Decision**: Start with a single `MentorService` orchestrator backed by deterministic services (`GeminiService`, SQLAlchemy persistence).
- **Consequences**: Lower token usage, predictable behavior, easier to test and extend in Phases 2–3.

## ADR-004: Structured JSON Responses from Gemini
- **Context**: The mentor needs to return not only conversational text, but also pedagogical metadata (teaching level, whether a hint was given, suggested next focus).
- **Decision**: Request structured JSON from Gemini matching a Pydantic schema (`MentorStructuredOutput`), with a safe fallback parser if the model returns plain text or malformed JSON.
- **Consequences**: Frontend can render teaching level badges and structured guidance reliably without fragile regex parsing.

## ADR-005: Monorepo Layout (`backend/` + `frontend/`)
- **Context**: Local-first app with FastAPI backend and React+Vite frontend.
- **Decision**: Keep `backend/` and `frontend/` as sibling directories under the project root, with `.env` at the project root (or loaded from root) so configuration stays unified.
- **Consequences**: Clear separation of concerns, independent test/build tooling, single `.env` for the user to manage.

## ADR-006: Deterministic Domain-Filtered Context Retrieval (No Vector DB)
- **Context**: Phase 2 requires retrieving relevant episodic/semantic memories and bounding historical messages without heavy dependencies.
- **Decision**: Use SQLite queries with deterministic keyword-based domain inference (`ContextService`) and configurable character/count limits instead of a vector database.
- **Consequences**: Zero extra infrastructure, deterministic testability, and transparent inclusion/exclusion reporting (`ContextDebugInfo`).

## ADR-007: Backend-Validated Memory Proposals & Profile Protection
- **Context**: Gemini should propose learning events, skill evidence, and semantic updates, but must not silently overwrite user-provided profile facts or inflate skill scores.
- **Decision**: Extend `MentorStructuredOutput` with an optional `MemoryProposal` validated by Pydantic and applied exclusively by `MemoryService`, which rejects `LearnerProfile` overrides and caps proficiency advancement when `assistance_level` is `worked_example` or `full_solution`.
- **Consequences**: Full auditability in `MemoryAuditLog` and strict separation between user facts, AI observations, and verified evidence.

## ADR-008: Relational Curriculum Prerequisites & Deterministic Task Lifecycle
- **Context**: Phase 3 requires prerequisite enforcement and strict task state transitions without introducing a graph database.
- **Decision**: Model `CurriculumTrack`, `CurriculumTopic`, and `TopicPrerequisite` in SQLite, and enforce `VALID_TRANSITIONS` + single-active-task + review-gated completion deterministically in `TaskService`.
- **Consequences**: Gemini cannot bypass prerequisites or mark tasks `Completed` without an approved review backed by verification evidence.

## ADR-009: Read-Only Workspace Inspection & Untrusted Data Fencing
- **Context**: Phase 4 inspects arbitrary local repositories that may contain `.env` secrets, symlinks, large binaries, or prompt-injection text.
- **Decision**: Enforce `Path.resolve().is_relative_to(root)`, default sensitive-file/dir exclusions, `shell=False` Git subprocesses, SHA-256 AST caching, and `[UNTRUSTED REPOSITORY DATA]` framing in `ContextService` and `/api/workspace/{id}/review`.
- **Consequences**: Safe local codebase inspection without autonomous file modification or secret leakage.

## ADR-010: Modular Starter Repositories, Optional VS Code & Monaco Editor
- **Context**: Phase 6 transforms FORGE from a chat/task tracker into an integrated engineering workspace where learners edit real codebases.
- **Decision**: Store starter codebases in `FORGE_WORKSPACE/assignments/<TICKET_KEY>/` from validated Python template specs (`app/starter_templates/`), initialize a local Git repo for real diffing, never overwrite existing learner files, keep VS Code integration optional with strict binary/path validation (`shell=False`), and embed `@monaco-editor/react` for in-browser editing backed by `PUT /api/workspace/{id}/file`.
- **Consequences**: Works seamlessly both with local VS Code and standalone in the browser while preserving local-first security boundaries.
