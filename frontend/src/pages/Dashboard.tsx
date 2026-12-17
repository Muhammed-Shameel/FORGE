import {
  Activity,
  Cpu,
  Database,
  MessageSquareCode,
  Play,
  ShieldCheck,
  Square,
  Terminal,
} from "lucide-react";
import type {
  ActiveTask,
  HealthStatus,
  LearningSession,
  MentorMessage,
  MentorStats,
  NavSection,
} from "../types/forge";

interface DashboardProps {
  health: HealthStatus | null;
  stats: MentorStats | null;
  recentMessages: MentorMessage[];
  currentSession: LearningSession | null;
  activeTask: ActiveTask | null;
  sessionGreeting: string | null;
  onResumeSession: () => void;
  onEndSession: () => void;
  onNavigate: (section: NavSection) => void;
}

export function Dashboard({
  health,
  stats,
  recentMessages,
  currentSession,
  activeTask,
  sessionGreeting,
  onResumeSession,
  onEndSession,
  onNavigate,
}: DashboardProps) {
  const latestMentorMsg = [...recentMessages]
    .reverse()
    .find((m) => m.role === "mentor");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">
            Engineering Dashboard
          </h1>
          <p className="text-sm text-slate-400">
            Local-first AI/ML Engineering Mentor · Phase 2 Persistent Memory
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {currentSession?.status === "active" ? (
            <button
              onClick={onEndSession}
              className="inline-flex items-center gap-2 rounded-md border border-slate-700 bg-slate-800 px-3 py-2 text-sm font-medium text-slate-200 transition hover:bg-slate-700"
            >
              <Square className="h-3.5 w-3.5 text-rose-400" />
              End Session
            </button>
          ) : (
            <button
              onClick={onResumeSession}
              className="inline-flex items-center gap-2 rounded-md border border-emerald-500/40 bg-emerald-500/15 px-3 py-2 text-sm font-medium text-emerald-300 transition hover:bg-emerald-500/25"
            >
              <Play className="h-3.5 w-3.5" />
              Resume Session
            </button>
          )}
          <button
            onClick={() => onNavigate("workspace")}
            className="inline-flex items-center gap-2 rounded-md bg-amber-500 px-3.5 py-2 text-sm font-medium text-slate-950 transition hover:bg-amber-400"
          >
            <MessageSquareCode className="h-4 w-4" />
            Open Mentor Workspace
          </button>
        </div>
      </div>

      {/* Session Continuity Banner */}
      {(sessionGreeting || activeTask || currentSession?.summary) && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-4 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-mono text-xs font-semibold uppercase text-amber-300">
              Session Continuity {currentSession ? `· #${currentSession.id} (${currentSession.status})` : ""}
            </span>
            {activeTask && (
              <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
                Task: {activeTask.title} ({activeTask.stage})
              </span>
            )}
          </div>
          <p className="mt-1.5 text-slate-200">
            {sessionGreeting ?? currentSession?.summary}
          </p>
        </div>
      )}

      {/* Status Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
          <div className="flex items-center justify-between text-xs font-medium text-slate-400">
            <span>GEMINI MODEL</span>
            <Cpu className="h-4 w-4 text-amber-400" />
          </div>
          <p className="mt-2 truncate font-mono text-sm font-semibold text-slate-100">
            {health?.gemini_model ?? "Unknown"}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {health?.gemini_configured ? (
              <span className="text-emerald-400">API key configured</span>
            ) : (
              <span className="text-rose-400">API key missing (.env)</span>
            )}
          </p>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
          <div className="flex items-center justify-between text-xs font-medium text-slate-400">
            <span>SQLITE STORAGE</span>
            <Database className="h-4 w-4 text-sky-400" />
          </div>
          <p className="mt-2 text-sm font-semibold text-slate-100">
            {health?.database_ok ? "Connected" : "Unavailable"}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {stats?.total_messages ?? 0} persisted messages
          </p>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
          <div className="flex items-center justify-between text-xs font-medium text-slate-400">
            <span>TOKEN USAGE</span>
            <Activity className="h-4 w-4 text-violet-400" />
          </div>
          <p className="mt-2 font-mono text-sm font-semibold text-slate-100">
            {(stats?.total_tokens ?? 0).toLocaleString()} tokens
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {stats?.successful_api_calls ?? 0} / {stats?.total_api_calls ?? 0} successful calls
          </p>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
          <div className="flex items-center justify-between text-xs font-medium text-slate-400">
            <span>CURRENT PROTOCOL</span>
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
          </div>
          <p className="mt-2 truncate text-sm font-semibold text-slate-100">
            {latestMentorMsg?.teaching_level ?? "LEVEL 1 — Investigation"}
          </p>
          <p className="mt-1 truncate text-xs text-slate-400">
            {latestMentorMsg?.next_focus ?? "Start a session in Mentor Workspace"}
          </p>
        </div>
      </div>

      {/* Recent Activity + Next Focus */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
              Recent Mentor Activity
            </h2>
            <button
              onClick={() => onNavigate("workspace")}
              className="text-xs font-medium text-amber-400 hover:text-amber-300"
            >
              View full thread →
            </button>
          </div>
          {recentMessages.length === 0 ? (
            <div className="mt-6 rounded-md border border-dashed border-slate-800 p-6 text-center">
              <Terminal className="mx-auto h-6 w-6 text-slate-500" />
              <p className="mt-2 text-sm text-slate-300">No mentoring sessions recorded yet.</p>
              <p className="mt-1 text-xs text-slate-500">
                Open the Mentor Workspace to start investigating an AI/ML engineering problem.
              </p>
            </div>
          ) : (
            <ul className="mt-4 space-y-3">
              {recentMessages.slice(-4).map((msg) => (
                <li
                  key={msg.id}
                  className="rounded-md border border-slate-800/80 bg-slate-950/60 p-3"
                >
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span className="font-mono font-semibold uppercase text-slate-300">
                      {msg.role === "user" ? "Learner" : "Senior Mentor"}
                    </span>
                    {msg.teaching_level && (
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-amber-300">
                        {msg.teaching_level}
                      </span>
                    )}
                  </div>
                  <p className="mt-1.5 line-clamp-2 text-sm text-slate-300">{msg.content}</p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Teaching Protocol
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-slate-400">
            FORGE guides you through an 8-level engineering workflow instead of handing out complete solutions:
          </p>
          <ol className="mt-3 space-y-1.5 text-xs text-slate-300">
            <li>1. Investigation — Inspect files & code</li>
            <li>2. Understanding — Explain existing behavior</li>
            <li>3. Planning — Propose approach & trade-offs</li>
            <li>4. Implementation — Write focused code</li>
            <li>5. Verification — Run tests & inspect output</li>
            <li>6. Code Review — Critique & refine</li>
            <li>7. Teach-back — Defend decisions</li>
            <li>8. Assessment — Record demonstrated skill</li>
          </ol>
        </div>
      </div>
    </div>
  );
}
