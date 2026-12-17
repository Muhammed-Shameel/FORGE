import { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  ClipboardList,
  LayoutDashboard,
  MessageSquareCode,
  Settings,
  UserCheck,
} from "lucide-react";
import { forgeApi } from "./api/client";
import { Dashboard } from "./pages/Dashboard";
import { EngineeringJournalPage } from "./pages/EngineeringJournalPage";
import { LearningProfilePage } from "./pages/LearningProfilePage";
import { MentorWorkspace } from "./pages/MentorWorkspace";
import { SettingsPage } from "./pages/SettingsPage";
import { TaskBoardPage } from "./pages/TaskBoardPage";
import type {
  ActiveTask,
  HealthStatus,
  LearningSession,
  MentorMessage,
  MentorStats,
  NavSection,
  SafeSettings,
} from "./types/forge";

const NAV_ITEMS: { id: NavSection; label: string; icon: typeof LayoutDashboard; phase?: string }[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "workspace", label: "Mentor Workspace", icon: MessageSquareCode },
  { id: "tasks", label: "Task Board", icon: ClipboardList },
  { id: "profile", label: "Learning Profile", icon: UserCheck },
  { id: "journal", label: "Engineering Journal", icon: BookOpen },
  { id: "settings", label: "Settings", icon: Settings },
];

export function App() {
  const [activeSection, setActiveSection] = useState<NavSection>("dashboard");
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [settings, setSettings] = useState<SafeSettings | null>(null);
  const [stats, setStats] = useState<MentorStats | null>(null);
  const [messages, setMessages] = useState<MentorMessage[]>([]);
  const [currentSession, setCurrentSession] = useState<LearningSession | null>(null);
  const [activeTask, setActiveTask] = useState<ActiveTask | null>(null);
  const [sessionGreeting, setSessionGreeting] = useState<string | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);

  const loadInitialData = useCallback(async () => {
    try {
      const [h, s, st, hist, sess, task] = await Promise.all([
        forgeApi.getHealth(),
        forgeApi.getSettings(),
        forgeApi.getStats(),
        forgeApi.getHistory(50),
        forgeApi.getCurrentSession(),
        forgeApi.getActiveTask(),
      ]);
      setHealth(h);
      setSettings(s);
      setStats(st);
      setMessages(hist);
      setCurrentSession(sess);
      setActiveTask(task);
      setBackendError(null);
    } catch (err) {
      setBackendError(
        err instanceof Error
          ? err.message
          : "Cannot connect to FORGE backend. Ensure FastAPI is running on port 8000."
      );
    }
  }, []);

  const handleResumeSession = async () => {
    const res = await forgeApi.resumeSession();
    setCurrentSession(res.session);
    setSessionGreeting(res.greeting);
    setActiveSection("workspace");
  };

  const handleEndSession = async () => {
    const ended = await forgeApi.endSession();
    setCurrentSession(ended);
    setSessionGreeting(ended.summary ?? "Session ended.");
  };

  useEffect(() => {
    void loadInitialData();
  }, [loadInitialData]);

  const handleMessageSent = (updatedMessages: MentorMessage[]) => {
    setMessages(updatedMessages);
    void forgeApi.getStats().then(setStats).catch(() => {});
  };

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 border-r border-slate-800 bg-slate-900/40 p-4">
        <div className="mb-6 px-2">
          <div className="flex items-center gap-2">
            <span className="inline-flex h-7 w-7 items-center justify-center rounded bg-amber-500 font-mono text-sm font-bold text-slate-950">
              F
            </span>
            <span className="text-base font-bold tracking-tight text-slate-100">
              FORGE
            </span>
          </div>
          <p className="mt-1 text-[11px] text-slate-400">
            AI/ML Engineering Mentor
          </p>
        </div>

        <nav className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveSection(item.id)}
                className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-sm font-medium transition ${
                  isActive
                    ? "bg-slate-800 text-amber-400"
                    : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-200"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {item.phase && (
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-500">
                    {item.phase}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-6">
        {backendError && (
          <div className="mb-6 rounded-md border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
            <p className="font-semibold">Backend Connection Error</p>
            <p className="mt-1 text-xs text-rose-300">{backendError}</p>
          </div>
        )}

        {activeSection === "dashboard" && (
          <Dashboard
            health={health}
            stats={stats}
            recentMessages={messages}
            currentSession={currentSession}
            activeTask={activeTask}
            sessionGreeting={sessionGreeting}
            onResumeSession={() => void handleResumeSession()}
            onEndSession={() => void handleEndSession()}
            onNavigate={setActiveSection}
          />
        )}

        {activeSection === "workspace" && (
          <MentorWorkspace
            geminiConfigured={health?.gemini_configured ?? false}
            messages={messages}
            onMessageSent={handleMessageSent}
          />
        )}

        {activeSection === "profile" && <LearningProfilePage />}

        {activeSection === "journal" && <EngineeringJournalPage />}

        {activeSection === "settings" && <SettingsPage settings={settings} />}

        {activeSection === "tasks" && <TaskBoardPage />}
      </main>
    </div>
  );
}

export default App;
