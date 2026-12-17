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
  EngineeringTask,
  HealthStatus,
  LearningSession,
  MentorMessage,
  MentorStats,
  NavSection,
  SafeSettings,
  Skill,
} from "./types/forge";

const NAV_ITEMS: { id: NavSection; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "dashboard", label: "Engineering Home", icon: LayoutDashboard },
  { id: "workspace", label: "Engineering Workspace", icon: MessageSquareCode },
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
  const [tasks, setTasks] = useState<EngineeringTask[]>([]);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<number | null>(null);
  const [sessionGreeting, setSessionGreeting] = useState<string | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);

  const refreshTasks = useCallback(async () => {
    const tList = await forgeApi.getTasks();
    setTasks(tList);
  }, []);

  const loadInitialData = useCallback(async () => {
    try {
      const [h, s, st, hist, sess, tList, skList] = await Promise.all([
        forgeApi.getHealth(),
        forgeApi.getSettings(),
        forgeApi.getStats(),
        forgeApi.getHistory(50),
        forgeApi.getCurrentSession(),
        forgeApi.getTasks(),
        forgeApi.getSkills(),
      ]);
      setHealth(h);
      setSettings(s);
      setStats(st);
      setMessages(hist);
      setCurrentSession(sess);
      setTasks(tList);
      setSkills(skList);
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

  const handleStartWorking = async (taskId: number, openVscode = true) => {
    await forgeApi.startWorking(taskId, openVscode);
    await refreshTasks();
    setSelectedTaskId(taskId);
    setActiveSection("workspace");
  };

  const handleOpenTaskWorkspace = (taskId: number) => {
    setSelectedTaskId(taskId);
    setActiveSection("workspace");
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
                className={`flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition ${
                  isActive
                    ? "bg-slate-800 text-amber-400"
                    : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-200"
                }`}
              >
                <Icon className="h-4 w-4" />
                {item.label}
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
            tasks={tasks}
            skills={skills}
            sessionGreeting={sessionGreeting}
            onResumeSession={() => void handleResumeSession()}
            onEndSession={() => void handleEndSession()}
            onStartWorking={handleStartWorking}
            onOpenTaskWorkspace={handleOpenTaskWorkspace}
            onNavigate={setActiveSection}
          />
        )}

        {activeSection === "workspace" && (
          <MentorWorkspace
            geminiConfigured={health?.gemini_configured ?? false}
            messages={messages}
            tasks={tasks}
            selectedTaskId={selectedTaskId}
            onSelectTask={setSelectedTaskId}
            onTasksChanged={refreshTasks}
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
