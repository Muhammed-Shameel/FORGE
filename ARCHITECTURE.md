# FORGE Architecture

## Overview

FORGE is a local-first AI/ML Engineering Mentor built as a decoupled client-server web application running on localhost.

```
┌──────────────────────────────────────────────────────────┐
│                  Frontend (React + Vite)                 │
│  TypeScript · Tailwind CSS · Dashboard · Mentor Chat     │
└────────────────────────────┬─────────────────────────────┘
                             │ HTTP / JSON (REST API)
                             ▼
┌──────────────────────────────────────────────────────────┐
│                   Backend (FastAPI)                      │
│  Routes: /health, /mentor, /memory, /sessions, /tasks,   │
│          /workspace                                      │
│  Services: Mentor, Gemini, Context, Memory, Session,     │
│            Task, Repo (AST, Search, Git),                │
│            StarterRepo, VSCode                           │
│  Templates: Modular starter codebases (starter_templates/)│
│  Prompts: Modular versioned templates (app/prompts/)     │
└──────────────┬───────────────────────────┬───────────────┘
               │                           │
               ▼                           ▼
┌──────────────────────────┐  ┌────────────────────────────┐
│     SQLite (forge.db)    │  │  Google Gemini API         │
│  SQLAlchemy ORM          │  │  (google-genai SDK)        │
│  Profile, Skills, Events │  │  Server-side key only      │
│  Curriculum, Tasks,      │  │                            │
│  Workspaces, Cache, Logs │  │                            │
└──────────────────────────┘  └────────────────────────────┘
```

## Directory Structure

```
SeniorAI/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/       # FastAPI route handlers (health, mentor, settings)
│   │   ├── core/             # Config (pydantic-settings) and logging
│   │   ├── db/               # SQLAlchemy engine, Base, session dependency
│   │   ├── models/           # ORM models (SQLite tables)
│   │   ├── prompts/          # Modular, versioned prompt templates
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── services/         # Business logic (Gemini, Mentor, StarterRepo, VSCode)
│   │   ├── starter_templates/# Validated starter codebase templates
│   │   └── main.py           # FastAPI application entrypoint
│   ├── tests/                # Pytest test suite
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/              # Typed HTTP client for backend API
│   │   ├── components/       # Reusable UI components
│   │   ├── pages/            # Dashboard, MentorWorkspace, Settings
│   │   ├── types/            # TypeScript interfaces
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   └── vite.config.ts
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## Key Architectural Principles

1. **Security & Secrets**: `GEMINI_API_KEY` is loaded strictly on the backend via `python-dotenv` / `pydantic-settings` and never exposed in API responses or frontend bundles.
2. **Centralized AI Integration**: All Gemini calls go through `GeminiService`, which handles model selection from `GEMINI_MODEL`, timeouts, rate limits, malformed JSON, and token usage logging.
3. **Token Efficiency**: Prompts are compact and version-controlled. Only recent/relevant context is sent to Gemini rather than unbounded chat transcripts.
4. **SQLite as Source of Truth**: All mentor interactions, token usage logs, and (in Phase 2+) learner profile, task state, and session summaries live in SQLite.
