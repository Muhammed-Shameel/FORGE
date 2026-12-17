# FORGE — AI/ML Engineering Mentor

FORGE is a local-first AI/ML Engineering Mentor designed to help junior engineers build independent engineering judgment rather than relying on an AI to generate complete solutions.

It simulates working under a Senior AI/ML Engineer who guides you through an 8-level teaching protocol (Investigation → Understanding → Planning → Implementation → Verification → Code Review → Teach-back → Assessment) with progressive hints.

---

## Current Status: Phase 1 (Working Foundation)

- **Backend**: FastAPI + Pydantic + SQLAlchemy + SQLite + Google Gen AI SDK (`google-genai`)
- **Frontend**: React + Vite + TypeScript + Tailwind CSS
- **Core Capabilities**:
  - Health and safe configuration status endpoints (`/api/health`, `/api/settings`)
  - Centralized `GeminiService` with structured JSON output, error/timeout/rate-limit handling, and token usage logging
  - Persistent mentor chat history and token usage statistics in SQLite (`/api/mentor/chat`, `/api/mentor/history`, `/api/mentor/stats`)
  - Engineering Dashboard, Mentor Workspace, and Settings UI

---

## Project Structure

```text
SeniorAI/
├── backend/
│   ├── app/
│   │   ├── api/routes/       # health.py, mentor.py, settings.py
│   │   ├── core/             # config.py, logging.py
│   │   ├── db/               # base.py, session.py
│   │   ├── models/           # mentor.py (MentorMessage, TokenUsageLog)
│   │   ├── prompts/          # mentor_system.py (versioned system prompt)
│   │   ├── schemas/          # mentor.py (Pydantic schemas)
│   │   ├── services/         # gemini_service.py, mentor_service.py
│   │   └── main.py           # FastAPI entrypoint
│   ├── tests/                # Pytest test suite
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/              # Typed API client
│   │   ├── pages/            # Dashboard, MentorWorkspace, SettingsPage
│   │   ├── types/            # TypeScript interfaces
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   └── vite.config.ts
├── .env.example
├── .gitignore
├── ARCHITECTURE.md
├── DECISIONS.md
├── DEVELOPMENT_LOG.md
├── LICENSE
├── NEXT_STEPS.md
├── PROJECT_STATE.md
└── README.md
```

---

## Setup & Installation (Windows PowerShell)

### 1. Configure Environment Variables

Copy `.env.example` to `.env` at the project root and add your Gemini API key:

```powershell
Copy-Item .env.example .env
```

Edit `.env`:

```env
GEMINI_API_KEY=your_actual_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

> **Security**: `.env` is listed in `.gitignore`. Never commit `.env` or expose `GEMINI_API_KEY` to the frontend.

### 2. Backend Setup

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### 3. Frontend Setup

```powershell
npm --prefix frontend install
```

---

## Running Locally

Open two terminals from the project root (`SeniorAI/`):

**Terminal 1 — Backend (FastAPI on port 8000):**

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — Frontend (Vite on port 5173):**

```powershell
npm --prefix frontend run dev
```

Then open `http://localhost:5173` in your browser.

---

## Running Tests

Run the backend test suite (uses isolated temporary SQLite databases and mocked Gemini calls):

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

Build and type-check the frontend:

```powershell
npm --prefix frontend run build
```

---

## License

MIT License — see [LICENSE](LICENSE).
