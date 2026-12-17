import {
  ArrowRight,
  CheckCircle2,
  Code2,
  Cpu,
  FolderGit2,
  MessageSquareCode,
  Play,
  Sparkles,
  Square,
  Terminal,
} from "lucide-react";
import type {
  EngineeringTask,
  HealthStatus,
  LearningSession,
  MentorMessage,
  MentorStats,
  NavSection,
  Skill,
} from "../types/forge";

interface DashboardProps {
  health: HealthStatus | null;
  stats: MentorStats | null;
  recentMessages: MentorMessage[];
  currentSession: LearningSession | null;
  tasks: EngineeringTask[];
  skills: Skill[];
  sessionGreeting: string | null;
  onResumeSession: () => void;
  onEndSession: () => void;
  onStartWorking: (taskId: number, openVscode?: boolean) => Promise<void>;
  onOpenTaskWorkspace: (taskId: number) => void;
  onNavigate: (section: NavSection) => void;
}

const ACTIVE_STATUSES = new Set([
  "Assigned",
  "In Progress",
  "Under Review",
  "Changes Requested",
]);

const STAGES = [
  "Assign",
  "Investigate",
  "Plan",
  "Implement",
  "Test",
  "Review",
  "Teach-back",
];

export function Dashboard({
  health,
  stats,
  recentMessages,
  currentSession,
  tasks,
  skills,
  sessionGreeting,
  onResumeSession,
  onEndSession,
  onStartWorking,
  onOpenTaskWorkspace,
  onNavigate,
}: DashboardProps) {
  const activeTask = tasks.find((t) => ACTIVE_STATUSES.has(t.status)) ?? null;
  const nextAvailable = tasks.find((t) => t.status === "Available") ?? null;
  const focusTask = activeTask ?? nextAvailable ?? tasks[0] ?? null;
  const upcomingTasks = tasks.filter((t) => t.id !== focusTask?.id && t.status !== "Abandoned").slice(0, 4);

  const latestMentorMsg = [...recentMessages]
    .reverse()
    .find((m) => m.role === "mentor");

  const focusSkills = [...skills]
    .sort((a, b) => b.revision_priority - a.revision_priority)
    .slice(0, 5);

  const currentStageNum = focusTask?.next_action?.stage_number ?? 1;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800/80 pb-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-semibold tracking-tight text-slate-100">
              Engineering Home
            </h1>
            <span className="rounded border border-slate-800 bg-slate-900 px-2 py-0.5 font-mono text-[11px] text-slate-400">
              {health?.gemini_configured ? health.gemini_model : "Offline Mode"}
            </span>
          </div>
          <p className="mt-0.5 text-sm text-slate-400">
            Pick up your current ticket, inspect the codebase, and ship verified engineering work.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {currentSession?.status === "active" ? (
            <button
              onClick={onEndSession}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:bg-slate-800"
            >
              <Square className="h-3 w-3 text-rose-400" />
              End Session #{currentSession.id}
            </button>
          ) : (
            <button
              onClick={onResumeSession}
              className="inline-flex items-center gap-1.5 rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-300 transition hover:bg-emerald-500/20"
            >
              <Play className="h-3 w-3" />
              Resume Session
            </button>
          )}
          <button
            onClick={() => onNavigate("workspace")}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-100 transition hover:bg-slate-700"
          >
            <MessageSquareCode className="h-3.5 w-3.5 text-amber-400" />
            Engineering Workspace
          </button>
        </div>
      </div>

      {/* Session Continuity Notice */}
      {sessionGreeting && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-xs text-amber-100">
          <span className="font-mono font-semibold uppercase text-amber-400">Session Resumed: </span>
          {sessionGreeting}
        </div>
      )}

      {/* PRIMARY FOCUS: What Should I Work On Next? */}
      {focusTask ? (
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs font-bold text-amber-400">
                  {focusTask.ticket_key}
                </span>
                <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] font-medium text-slate-300">
                  {focusTask.technical_domain}
                </span>
                <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-400">
                  {focusTask.difficulty_label}
                </span>
                <span
                  className={`rounded px-2 py-0.5 text-[11px] font-medium ${
                    focusTask.status === "Completed"
                      ? "bg-emerald-500/15 text-emerald-300"
                      : ACTIVE_STATUSES.has(focusTask.status)
                      ? "bg-amber-500/15 text-amber-300"
                      : "bg-slate-800 text-slate-300"
                  }`}
                >
                  {focusTask.status}
                </span>
              </div>
              <h2 className="text-lg font-semibold text-slate-100">
                {focusTask.title}
              </h2>
              <p className="max-w-3xl text-sm text-slate-400">
                {focusTask.short_description}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              {focusTask.status === "Available" || !focusTask.workspace_id ? (
                <button
                  onClick={() => void onStartWorking(focusTask.id, true)}
                  className="inline-flex items-center gap-2 rounded-md bg-amber-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-amber-400"
                >
                  <Code2 className="h-4 w-4" />
                  Start Working
                </button>
              ) : (
                <>
                  <button
                    onClick={() => onOpenTaskWorkspace(focusTask.id)}
                    className="inline-flex items-center gap-2 rounded-md bg-amber-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-amber-400"
                  >
                    Continue Working
                    <ArrowRight className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => void onStartWorking(focusTask.id, true)}
                    className="inline-flex items-center gap-2 rounded-md border border-slate-700 bg-slate-800 px-3.5 py-2.5 text-sm font-medium text-slate-200 transition hover:bg-slate-700"
                  >
                    <Code2 className="h-4 w-4 text-sky-400" />
                    Open in VS Code
                  </button>
                </>
              )}
            </div>
          </div>

          {/* 7-Stage Progress Bar */}
          <div className="mt-5 grid grid-cols-7 gap-1.5">
            {STAGES.map((label, idx) => {
              const step = idx + 1;
              const isDone = focusTask.status === "Completed" || step < currentStageNum;
              const isCurrent = focusTask.status !== "Completed" && step === currentStageNum;
              return (
                <div key={label} className="space-y-1">
                  <div
                    className={`h-1.5 rounded-full transition ${
                      isDone
                        ? "bg-emerald-500"
                        : isCurrent
                        ? "bg-amber-500"
                        : "bg-slate-800"
                    }`}
                  />
                  <p
                    className={`truncate text-[10px] font-medium ${
                      isCurrent
                        ? "text-amber-300"
                        : isDone
                        ? "text-emerald-400"
                        : "text-slate-500"
                    }`}
                  >
                    {step}. {label}
                  </p>
                </div>
              );
            })}
          </div>

          {/* Next Action & Workspace Path */}
          <div className="mt-5 grid gap-3 border-t border-slate-800/80 pt-4 md:grid-cols-3">
            <div className="md:col-span-2 rounded-lg border border-amber-500/20 bg-slate-950/60 p-3.5">
              <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-amber-400">
                Next Recommended Action · {focusTask.next_action?.stage_title ?? "1. Assignment"}
              </p>
              <p className="mt-1 text-sm font-medium text-slate-100">
                {focusTask.next_action?.next_action ??
                  "Click Start Working to create your starter codebase."}
              </p>
              {focusTask.relevant_files.length > 0 && (
                <p className="mt-1.5 font-mono text-[11px] text-slate-400">
                  Key files: {focusTask.relevant_files.join(" · ")}
                </p>
              )}
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3.5">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <FolderGit2 className="h-3.5 w-3.5 text-slate-400" />
                Local Codebase
              </div>
              <p className="mt-1 truncate font-mono text-xs text-slate-200">
                {focusTask.workspace_path ?? "Not initialized yet (click Start Working)"}
              </p>
              <p className="mt-1.5 font-mono text-[11px] text-slate-500">
                Run: {focusTask.run_instructions || "pytest -v"}
              </p>
            </div>
          </div>
        </section>
      ) : (
        <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-center">
          <Sparkles className="mx-auto h-6 w-6 text-amber-400" />
          <h2 className="mt-2 text-base font-semibold text-slate-100">
            No Engineering Assignments Yet
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            Open the Task Board to generate your first AI/ML engineering ticket and starter codebase.
          </p>
          <button
            onClick={() => onNavigate("tasks")}
            className="mt-4 inline-flex items-center gap-2 rounded-md bg-amber-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-amber-400"
          >
            Go to Task Board
          </button>
        </section>
      )}

      {/* Secondary Grid: Assignments & Skills/Mentor */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Upcoming & Recent Tickets */}
        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Engineering Queue &amp; Recent Projects
            </h3>
            <button
              onClick={() => onNavigate("tasks")}
              className="text-xs font-medium text-amber-400 hover:text-amber-300"
            >
              View all →
            </button>
          </div>
          {upcomingTasks.length === 0 ? (
            <p className="text-xs text-slate-500">
              No other tickets in queue. Generate more from the Task Board.
            </p>
          ) : (
            <div className="space-y-2">
              {upcomingTasks.map((t) => (
                <button
                  key={t.id}
                  onClick={() => onOpenTaskWorkspace(t.id)}
                  className="flex w-full items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/50 px-3.5 py-2.5 text-left transition hover:border-slate-700 hover:bg-slate-900"
                >
                  <div className="min-w-0 pr-3">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] font-semibold text-amber-400">
                        {t.ticket_key}
                      </span>
                      <span className="truncate text-sm font-medium text-slate-200">
                        {t.title}
                      </span>
                    </div>
                    <p className="mt-0.5 truncate text-xs text-slate-500">
                      {t.technical_domain} · {t.assignment_category}
                    </p>
                  </div>
                  <span className="shrink-0 rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">
                    {t.status}
                  </span>
                </button>
              ))}
            </div>
          )}
        </section>

        {/* Skill Development & Latest Mentor Feedback */}
        <div className="space-y-6">
          <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Skill Development
              </h3>
              <button
                onClick={() => onNavigate("profile")}
                className="text-xs font-medium text-amber-400 hover:text-amber-300"
              >
                Full profile →
              </button>
            </div>
            <div className="space-y-2">
              {focusSkills.map((sk) => (
                <div
                  key={sk.id}
                  className="flex items-center justify-between rounded-md border border-slate-800/70 bg-slate-950/40 px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-medium text-slate-200">{sk.name}</span>
                    <span className="ml-2 text-slate-500">
                      {sk.successful_demonstrations} verified
                    </span>
                  </div>
                  <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                    {sk.proficiency_state}
                  </span>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
            <div className="mb-2 flex items-center justify-between">
              <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                <Terminal className="h-3.5 w-3.5 text-amber-400" />
                Recent Senior Engineer Feedback
              </h3>
              <span className="font-mono text-[11px] text-slate-500">
                {stats?.total_messages ?? 0} msgs · {stats?.total_tokens ?? 0} tok
              </span>
            </div>
            {latestMentorMsg ? (
              <p className="line-clamp-3 text-xs leading-relaxed text-slate-300">
                {latestMentorMsg.content}
              </p>
            ) : (
              <p className="text-xs text-slate-500">
                Start your assignment and ask your Senior Engineer mentor about the codebase.
              </p>
            )}
          </section>
        </div>
      </div>

      {/* Compact System Footer */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/60 pt-3 text-[11px] text-slate-500">
        <span className="flex items-center gap-1.5">
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
          Local-first SQLite &amp; workspace storage
        </span>
        <span className="flex items-center gap-1.5">
          <Cpu className="h-3.5 w-3.5 text-slate-500" />
          {health?.database_ok ? "Database OK" : "Checking DB"}
        </span>
      </div>
    </div>
  );
}
