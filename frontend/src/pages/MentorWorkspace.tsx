import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Code2,
  FileCode2,
  Folder,
  GitBranch,
  Lightbulb,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  Play,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  Terminal,
  XCircle,
} from "lucide-react";
import { forgeApi } from "../api/client";
import { CodeEditorPanel } from "../components/CodeEditorPanel";
import type {
  CodeReviewResult,
  EngineeringTask,
  FileContent,
  GitStatus,
  MentorMessage,
  SearchMatch,
  TaskDetail,
  TreeNode,
  WorkspaceRegistration,
} from "../types/forge";

interface MentorWorkspaceProps {
  geminiConfigured: boolean;
  messages: MentorMessage[];
  tasks: EngineeringTask[];
  selectedTaskId: number | null;
  onSelectTask: (taskId: number) => void;
  onTasksChanged: () => Promise<void>;
  onMessageSent: (newMessages: MentorMessage[]) => void;
}

export function MentorWorkspace({
  geminiConfigured,
  messages,
  tasks,
  selectedTaskId,
  onSelectTask,
  onTasksChanged,
  onMessageSent,
}: MentorWorkspaceProps) {
  const [showLeft, setShowLeft] = useState(true);
  const [showRight, setShowRight] = useState(true);

  // Active ticket detail
  const [taskDetail, setTaskDetail] = useState<TaskDetail | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [actionErr, setActionErr] = useState<string | null>(null);
  const [runningTests, setRunningTests] = useState(false);
  const [startingWork, setStartingWork] = useState(false);

  // Workspace & Explorer
  const [leftTab, setLeftTab] = useState<"files" | "search" | "git">("files");
  const [activeWs, setActiveWs] = useState<WorkspaceRegistration | null>(null);
  const [tree, setTree] = useState<TreeNode | null>(null);
  const [expandedDirs, setExpandedDirs] = useState<Set<string>>(new Set(["."]));
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchMatch[]>([]);
  const [gitStatus, setGitStatus] = useState<GitStatus | null>(null);
  const [gitDiffText, setGitDiffText] = useState<string | null>(null);

  // Center Editor
  const [openFile, setOpenFile] = useState<FileContent | null>(null);
  const [centerMode, setCenterMode] = useState<"brief" | "file" | "diff">("brief");
  const [savingFile, setSavingFile] = useState(false);

  // Right Panel: Mentor & Workflow
  const [rightTab, setRightTab] = useState<"mentor" | "workflow">("mentor");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [reviewResult, setReviewResult] = useState<CodeReviewResult | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  // Workflow forms
  const [invNotes, setInvNotes] = useState("");
  const [planUnderstanding, setPlanUnderstanding] = useState("");
  const [planCause, setPlanCause] = useState("");
  const [planSolution, setPlanSolution] = useState("");
  const [planTesting, setPlanTesting] = useState("");
  const [subSummary, setSubSummary] = useState("");
  const [subExplanation, setSubExplanation] = useState("");
  const [tbAnswers, setTbAnswers] = useState<string[]>([]);
  const [workflowBusy, setWorkflowBusy] = useState(false);

  const currentTask =
    tasks.find((t) => t.id === selectedTaskId) ??
    tasks.find((t) => ["Assigned", "In Progress", "Under Review", "Changes Requested"].includes(t.status)) ??
    tasks[0] ??
    null;

  const loadWorkspaceData = useCallback(async (wsId: number) => {
    try {
      const [t, gs] = await Promise.all([
        forgeApi.getWorkspaceTree(wsId),
        forgeApi.getGitStatus(wsId),
      ]);
      setTree(t);
      setGitStatus(gs);
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Failed to load workspace files.");
    }
  }, []);

  const refreshTaskAndWorkspace = useCallback(
    async (taskId: number) => {
      try {
        const detail = await forgeApi.getTaskDetail(taskId);
        setTaskDetail(detail);
        setInvNotes(detail.task.learner_notes || "");
        const wsId = detail.task.workspace_id;
        if (wsId) {
          const allWs = await forgeApi.getWorkspaces();
          const matched = allWs.find((w) => w.id === wsId) ?? null;
          setActiveWs(matched);
          if (matched) {
            await loadWorkspaceData(matched.id);
          }
        } else {
          setActiveWs(null);
          setTree(null);
          setGitStatus(null);
        }
      } catch (err) {
        setActionErr(err instanceof Error ? err.message : "Failed to load ticket.");
      }
    },
    [loadWorkspaceData]
  );

  useEffect(() => {
    if (currentTask) {
      void refreshTaskAndWorkspace(currentTask.id);
    }
  }, [currentTask?.id, refreshTaskAndWorkspace]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  const handleOpenFile = async (relPath: string) => {
    if (!activeWs) return;
    setActionErr(null);
    try {
      const content = await forgeApi.readWorkspaceFile(activeWs.id, relPath);
      setOpenFile(content);
      setCenterMode("file");
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Cannot open file.");
    }
  };

  const handleSaveFile = async (relPath: string, content: string) => {
    if (!activeWs) return;
    setSavingFile(true);
    setActionErr(null);
    try {
      const saved = await forgeApi.saveWorkspaceFile(activeWs.id, relPath, content);
      setOpenFile(saved);
      setActionMsg(`Saved ${relPath}`);
      const gs = await forgeApi.getGitStatus(activeWs.id);
      setGitStatus(gs);
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Failed to save file.");
    } finally {
      setSavingFile(false);
    }
  };

  const handleStartWorkingOrVSCode = async (openVscode = true) => {
    if (!currentTask) return;
    setStartingWork(true);
    setActionErr(null);
    setActionMsg(null);
    try {
      const res = await forgeApi.startWorking(currentTask.id, openVscode);
      await onTasksChanged();
      await refreshTaskAndWorkspace(currentTask.id);
      setActionMsg(
        res.vscode_opened
          ? `Workspace ready & opened in VS Code (${res.workspace_path})`
          : `Workspace ready at ${res.workspace_path}. ${res.vscode_message}`
      );
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Could not initialize workspace.");
    } finally {
      setStartingWork(false);
    }
  };

  const handleRunTests = async () => {
    if (!currentTask) return;
    setRunningTests(true);
    setActionErr(null);
    setActionMsg(null);
    try {
      const res = await forgeApi.runWorkspaceTests(currentTask.id);
      await onTasksChanged();
      await refreshTaskAndWorkspace(currentTask.id);
      setRightTab("workflow");
      setActionMsg(
        res.test_run.passed
          ? "Tests passed! Ready for code review."
          : `Tests failed (exit code ${res.exit_code}). Check Workflow → Tests output.`
      );
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Test execution failed.");
    } finally {
      setRunningTests(false);
    }
  };

  const handleSendChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || sending) return;
    setSending(true);
    setActionErr(null);
    try {
      const res = await forgeApi.sendChat(input.trim());
      onMessageSent([...messages, res.user_message, res.mentor_message]);
      setInput("");
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Mentor request failed.");
    } finally {
      setSending(false);
    }
  };

  const handleRequestHint = async () => {
    if (!currentTask || workflowBusy) return;
    setWorkflowBusy(true);
    setActionErr(null);
    try {
      const hint = await forgeApi.requestHint(currentTask.id, {
        learner_question: "Give me a progressive hint for the current stage without giving away the solution.",
      });
      setActionMsg(`Hint (Level ${hint.hint_level}): ${hint.hint_text}`);
      await refreshTaskAndWorkspace(currentTask.id);
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Could not fetch hint.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleReviewFileOrDiff = async (targetType: "file" | "git_diff", relPath?: string) => {
    if (!activeWs) return;
    setWorkflowBusy(true);
    setActionErr(null);
    try {
      const res = await forgeApi.reviewWorkspaceCode(activeWs.id, {
        target_type: targetType,
        rel_path: relPath,
      });
      setReviewResult(res);
      setRightTab("mentor");
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Code review failed.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleViewDiff = async () => {
    if (!activeWs) return;
    try {
      const diff = await forgeApi.getGitDiff(activeWs.id);
      setGitDiffText(diff.diff_text || "No uncommitted changes yet.");
      setCenterMode("diff");
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Could not load git diff.");
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWs || !searchQuery.trim()) return;
    try {
      const res = await forgeApi.searchWorkspace(activeWs.id, searchQuery.trim());
      setSearchResults(res);
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Search failed.");
    }
  };

  const handleSaveInvestigation = async () => {
    if (!currentTask || !invNotes.trim()) return;
    setWorkflowBusy(true);
    try {
      await forgeApi.saveInvestigation(currentTask.id, invNotes.trim());
      await onTasksChanged();
      await refreshTaskAndWorkspace(currentTask.id);
      setActionMsg("Investigation notes saved.");
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Failed to save investigation.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleSubmitPlan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentTask) return;
    setWorkflowBusy(true);
    setActionErr(null);
    try {
      await forgeApi.submitPlan(currentTask.id, {
        investigation_notes: invNotes,
        problem_understanding: planUnderstanding,
        likely_cause: planCause,
        files_to_modify: currentTask.relevant_files,
        proposed_solution: planSolution,
        potential_risks: "",
        testing_plan: planTesting,
      });
      await onTasksChanged();
      await refreshTaskAndWorkspace(currentTask.id);
      setActionMsg("Implementation plan reviewed by Senior Engineer.");
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Failed to submit plan.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleSubmitForReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentTask) return;
    setWorkflowBusy(true);
    setActionErr(null);
    try {
      let diffText = "";
      if (activeWs) {
        const diff = await forgeApi.getGitDiff(activeWs.id);
        diffText = diff.diff_text;
      }
      const latestRun = taskDetail?.test_runs[0];
      await forgeApi.submitTask(currentTask.id, {
        submission_summary: subSummary,
        code_or_diff: diffText,
        verification_evidence_type: "test_execution",
        verification_output: latestRun?.output_summary || "Tests executed in workspace.",
        learner_explanation: subExplanation,
      });
      await onTasksChanged();
      await refreshTaskAndWorkspace(currentTask.id);
      setActionMsg("Submitted for Senior Engineer review.");
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Submission failed.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleStartTeachBack = async () => {
    if (!currentTask) return;
    setWorkflowBusy(true);
    try {
      const tb = await forgeApi.generateTeachBack(currentTask.id);
      setTbAnswers(new Array(tb.questions.length).fill(""));
      await refreshTaskAndWorkspace(currentTask.id);
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Could not generate teach-back questions.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleEvaluateTeachBack = async () => {
    if (!currentTask) return;
    setWorkflowBusy(true);
    try {
      await forgeApi.evaluateTeachBack(currentTask.id, tbAnswers);
      await onTasksChanged();
      await refreshTaskAndWorkspace(currentTask.id);
      setActionMsg("Teach-back evaluated.");
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Teach-back evaluation failed.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleCompleteTask = async () => {
    if (!currentTask) return;
    setWorkflowBusy(true);
    try {
      await forgeApi.transitionTask(currentTask.id, "Completed", "All stages verified");
      await onTasksChanged();
      await refreshTaskAndWorkspace(currentTask.id);
      setActionMsg("Assignment marked Completed!");
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Cannot complete task yet.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleNextActionCTA = () => {
    const cta = currentTask?.next_action?.cta_action;
    const targetFile = currentTask?.next_action?.target_file;
    if (!cta) return;
    if (cta === "start_working") void handleStartWorkingOrVSCode(true);
    else if (cta === "open_file" && targetFile) void handleOpenFile(targetFile);
    else if (cta === "submit_plan" || cta === "submit_review" || cta === "teach_back") setRightTab("workflow");
    else if (cta === "run_tests") void handleRunTests();
    else if (cta === "complete_task") void handleCompleteTask();
  };

  const toggleDir = (path: string) => {
    setExpandedDirs((prev) => {
      const next = new Set(prev);
      if (next.has(path)) next.delete(path);
      else next.add(path);
      return next;
    });
  };

  const renderTree = (node: TreeNode, depth = 0) => {
    if (node.is_dir) {
      const isOpen = expandedDirs.has(node.rel_path);
      return (
        <div key={node.rel_path}>
          <button
            onClick={() => toggleDir(node.rel_path)}
            style={{ paddingLeft: `${depth * 12 + 6}px` }}
            className="flex w-full items-center gap-1.5 rounded py-1 pr-2 text-left text-xs text-slate-300 hover:bg-slate-800/70"
          >
            {isOpen ? <ChevronDown className="h-3.5 w-3.5 shrink-0" /> : <ChevronRight className="h-3.5 w-3.5 shrink-0" />}
            <Folder className="h-3.5 w-3.5 shrink-0 text-amber-400/80" />
            <span className="truncate">{node.name}</span>
          </button>
          {isOpen && node.children.map((ch) => renderTree(ch, depth + 1))}
        </div>
      );
    }
    const isSelected = centerMode === "file" && openFile?.rel_path === node.rel_path;
    return (
      <button
        key={node.rel_path}
        onClick={() => void handleOpenFile(node.rel_path)}
        style={{ paddingLeft: `${depth * 12 + 22}px` }}
        className={`flex w-full items-center gap-1.5 rounded py-1 pr-2 text-left text-xs transition ${
          isSelected ? "bg-amber-500/15 text-amber-300" : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
        }`}
      >
        <FileCode2 className="h-3.5 w-3.5 shrink-0" />
        <span className="truncate font-mono">{node.name}</span>
      </button>
    );
  };

  const latestTest = taskDetail?.test_runs[0] ?? null;
  const latestReview = taskDetail?.reviews[0] ?? null;
  const latestTb = taskDetail?.teach_backs[0] ?? null;
  const nextAction = taskDetail?.task.next_action ?? currentTask?.next_action ?? null;

  return (
    <div className="flex h-[calc(100vh-3rem)] flex-col overflow-hidden rounded-xl border border-slate-800 bg-slate-950">
      {/* Top Bar */}
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-900/80 px-3 py-2">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowLeft(!showLeft)}
            className="rounded p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
            title="Toggle Project Explorer"
          >
            {showLeft ? <PanelLeftClose className="h-4 w-4" /> : <PanelLeftOpen className="h-4 w-4" />}
          </button>

          <select
            value={currentTask?.id ?? ""}
            onChange={(e) => onSelectTask(Number(e.target.value))}
            className="rounded border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs font-medium text-slate-100 focus:border-amber-500 focus:outline-none"
          >
            {tasks.map((t) => (
              <option key={t.id} value={t.id}>
                {t.ticket_key} — {t.title} ({t.status})
              </option>
            ))}
          </select>

          {currentTask && (
            <span className="hidden rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300 md:inline">
              {currentTask.technical_domain}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setCenterMode("brief")}
            className={`rounded px-2.5 py-1 text-xs font-medium ${
              centerMode === "brief" ? "bg-slate-800 text-amber-300" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Ticket Brief
          </button>
          <button
            onClick={() => void handleStartWorkingOrVSCode(true)}
            disabled={!currentTask || startingWork}
            className="inline-flex items-center gap-1.5 rounded bg-sky-500/15 border border-sky-500/40 px-2.5 py-1 text-xs font-medium text-sky-300 hover:bg-sky-500/25 disabled:opacity-50"
          >
            <Code2 className="h-3.5 w-3.5" />
            {startingWork ? "Opening..." : activeWs ? "Open in VS Code" : "Start Working"}
          </button>
          <button
            onClick={() => void handleRunTests()}
            disabled={!currentTask || !activeWs || runningTests}
            className="inline-flex items-center gap-1.5 rounded bg-emerald-500/15 border border-emerald-500/40 px-2.5 py-1 text-xs font-medium text-emerald-300 hover:bg-emerald-500/25 disabled:opacity-50"
          >
            <Play className="h-3 w-3" />
            {runningTests ? "Running..." : "Run Tests"}
          </button>
          <button
            onClick={() => setShowRight(!showRight)}
            className="rounded p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
            title="Toggle Senior Engineer Panel"
          >
            {showRight ? <PanelRightClose className="h-4 w-4" /> : <PanelRightOpen className="h-4 w-4" />}
          </button>
        </div>
      </header>

      {/* Feedback Banners */}
      {(actionMsg || actionErr) && (
        <div
          className={`flex items-center justify-between border-b px-3 py-1.5 text-xs ${
            actionErr
              ? "border-rose-500/30 bg-rose-500/10 text-rose-200"
              : "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
          }`}
        >
          <span>{actionErr ?? actionMsg}</span>
          <button
            onClick={() => {
              setActionErr(null);
              setActionMsg(null);
            }}
            className="ml-4 text-[11px] opacity-75 hover:opacity-100"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main 3-Panel Body */}
      <div className="flex min-h-0 flex-1">
        {/* LEFT: Project Explorer */}
        {showLeft && (
          <aside className="flex w-64 shrink-0 flex-col border-r border-slate-800 bg-slate-900/40">
            <div className="flex border-b border-slate-800 text-xs">
              {(["files", "search", "git"] as const).map((tab) => (
                <button
                  key={tab}
                  onClick={() => setLeftTab(tab)}
                  className={`flex-1 py-2 font-medium capitalize ${
                    leftTab === tab ? "border-b-2 border-amber-400 text-amber-300" : "text-slate-400"
                  }`}
                >
                  {tab}
                </button>
              ))}
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto p-2">
              {!activeWs ? (
                <div className="p-3 text-center text-xs text-slate-500">
                  <p>No starter codebase initialized for this ticket yet.</p>
                  <button
                    onClick={() => void handleStartWorkingOrVSCode(false)}
                    className="mt-2 rounded bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950"
                  >
                    Create Starter Repo
                  </button>
                </div>
              ) : leftTab === "files" ? (
                <div>
                  <div className="mb-1.5 flex items-center justify-between px-1 text-[10px] font-semibold uppercase text-slate-500">
                    <span className="truncate">{activeWs.name}</span>
                    <button onClick={() => void loadWorkspaceData(activeWs.id)} title="Refresh tree">
                      <RefreshCw className="h-3 w-3 hover:text-slate-300" />
                    </button>
                  </div>
                  {tree ? renderTree(tree) : <p className="px-2 text-xs text-slate-500">Loading...</p>}
                </div>
              ) : leftTab === "search" ? (
                <div className="space-y-2">
                  <form onSubmit={(e) => void handleSearch(e)} className="flex gap-1">
                    <input
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search code..."
                      className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-100"
                    />
                    <button type="submit" className="rounded bg-slate-800 px-2 text-slate-300">
                      <Search className="h-3.5 w-3.5" />
                    </button>
                  </form>
                  <div className="space-y-1">
                    {searchResults.map((m, i) => (
                      <button
                        key={i}
                        onClick={() => void handleOpenFile(m.rel_path)}
                        className="block w-full rounded border border-slate-800/80 bg-slate-950/60 p-1.5 text-left text-[11px] hover:border-slate-700"
                      >
                        <div className="font-mono text-amber-400">
                          {m.rel_path}:{m.line_number}
                        </div>
                        <div className="truncate font-mono text-slate-400">{m.line_text}</div>
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="space-y-2 text-xs">
                  <div className="flex items-center gap-1.5 font-mono text-slate-300">
                    <GitBranch className="h-3.5 w-3.5 text-amber-400" />
                    {gitStatus?.branch ?? "no-git"}
                  </div>
                  <button
                    onClick={() => void handleViewDiff()}
                    className="w-full rounded border border-slate-700 bg-slate-800 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                  >
                    View Git Diff
                  </button>
                  <button
                    onClick={() => void handleReviewFileOrDiff("git_diff")}
                    disabled={workflowBusy}
                    className="w-full rounded bg-amber-500/15 border border-amber-500/30 py-1.5 text-xs font-medium text-amber-300 hover:bg-amber-500/25"
                  >
                    AI Review Diff
                  </button>
                  {gitStatus && (
                    <div className="space-y-1 pt-1 text-[11px] text-slate-400">
                      <p>Modified: {gitStatus.modified.length}</p>
                      <p>Untracked: {gitStatus.untracked.length}</p>
                    </div>
                  )}
                </div>
              )}
            </div>
          </aside>
        )}

        {/* CENTER: Code Workspace / Ticket Brief / Git Diff */}
        <main className="min-w-0 flex-1 bg-slate-950">
          {centerMode === "file" && openFile ? (
            <CodeEditorPanel
              file={openFile}
              saving={savingFile}
              onSave={handleSaveFile}
              onReviewFile={(path) => void handleReviewFileOrDiff("file", path)}
            />
          ) : centerMode === "diff" && gitDiffText !== null ? (
            <div className="flex h-full flex-col">
              <div className="flex items-center justify-between border-b border-slate-800 bg-slate-900/70 px-4 py-2 text-xs">
                <span className="font-mono font-semibold text-slate-200">Git Diff (HEAD)</span>
                <button
                  onClick={() => setCenterMode("brief")}
                  className="text-slate-400 hover:text-slate-200"
                >
                  Close Diff
                </button>
              </div>
              <pre className="flex-1 overflow-auto p-4 font-mono text-xs leading-relaxed text-slate-200">
                {gitDiffText}
              </pre>
            </div>
          ) : currentTask ? (
            <div className="h-full overflow-y-auto p-6 space-y-5">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-amber-400">
                    {currentTask.ticket_key}
                  </span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">
                    {currentTask.assignment_category}
                  </span>
                </div>
                <h2 className="mt-1 text-lg font-semibold text-slate-100">{currentTask.title}</h2>
                <p className="mt-1 text-sm text-slate-300">{currentTask.engineering_scenario}</p>
              </div>

              {currentTask.relevant_files.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Files to Investigate
                  </h3>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {currentTask.relevant_files.map((f) => (
                      <button
                        key={f}
                        onClick={() => void handleOpenFile(f)}
                        disabled={!activeWs}
                        className="inline-flex items-center gap-1.5 rounded border border-slate-800 bg-slate-900 px-2.5 py-1.5 font-mono text-xs text-amber-300 hover:border-amber-500/40 disabled:opacity-50"
                      >
                        <FileCode2 className="h-3.5 w-3.5" />
                        {f}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="grid gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Acceptance Criteria
                  </h3>
                  <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-300">
                    {currentTask.acceptance_criteria.map((c, i) => (
                      <li key={i}>{c}</li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Local Workspace
                  </h3>
                  <p className="mt-2 break-all font-mono text-xs text-slate-300">
                    {currentTask.workspace_path ?? "Click Start Working to initialize."}
                  </p>
                  <p className="mt-2 font-mono text-[11px] text-slate-500">
                    Verification: {currentTask.run_instructions || "pytest -v"}
                  </p>
                </div>
              </div>
            </div>
          ) : (
            <div className="flex h-full items-center justify-center text-sm text-slate-500">
              Select or generate a ticket to begin.
            </div>
          )}
        </main>

        {/* RIGHT: Senior Engineer Mentor & Guided Workflow */}
        {showRight && (
          <aside className="flex w-96 shrink-0 flex-col border-l border-slate-800 bg-slate-900/40">
            <div className="flex border-b border-slate-800 text-xs">
              <button
                onClick={() => setRightTab("mentor")}
                className={`flex-1 py-2.5 font-medium ${
                  rightTab === "mentor" ? "border-b-2 border-amber-400 text-amber-300" : "text-slate-400"
                }`}
              >
                Senior Engineer
              </button>
              <button
                onClick={() => setRightTab("workflow")}
                className={`flex-1 py-2.5 font-medium ${
                  rightTab === "workflow" ? "border-b-2 border-amber-400 text-amber-300" : "text-slate-400"
                }`}
              >
                Ticket Workflow
              </button>
            </div>

            {rightTab === "mentor" ? (
              <div className="flex min-h-0 flex-1 flex-col">
                <div className="flex items-center justify-between border-b border-slate-800/80 px-3 py-2">
                  <span className="text-[11px] text-slate-400">
                    {geminiConfigured ? "Mentor Online" : "Offline Mode"}
                  </span>
                  <button
                    onClick={() => void handleRequestHint()}
                    disabled={!currentTask || workflowBusy}
                    className="inline-flex items-center gap-1 rounded border border-amber-500/30 bg-amber-500/10 px-2 py-1 text-[11px] font-medium text-amber-300 hover:bg-amber-500/20 disabled:opacity-50"
                  >
                    <Lightbulb className="h-3 w-3" />
                    Progressive Hint
                  </button>
                </div>

                {reviewResult && (
                  <div className="border-b border-slate-800 bg-slate-900 p-3 text-xs space-y-1.5 max-h-48 overflow-y-auto">
                    <div className="flex items-center justify-between font-semibold text-amber-300">
                      <span>Code Review Summary</span>
                      <button onClick={() => setReviewResult(null)} className="text-[10px] text-slate-400">
                        Close
                      </button>
                    </div>
                    <p className="text-slate-200">{reviewResult.summary}</p>
                    {reviewResult.issues.map((iss, idx) => (
                      <div key={idx} className="rounded bg-slate-950 p-2 border border-slate-800">
                        <span className="font-mono text-[10px] uppercase text-rose-400">
                          [{iss.severity}] {iss.location}
                        </span>
                        <p className="mt-0.5 text-slate-300">{iss.description}</p>
                      </div>
                    ))}
                  </div>
                )}

                <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3">
                  {messages.slice(-20).map((m) => (
                    <div
                      key={m.id}
                      className={`rounded-lg px-3 py-2 text-xs leading-relaxed ${
                        m.role === "user"
                          ? "ml-6 bg-slate-800 text-slate-100"
                          : "mr-4 border border-slate-800 bg-slate-950/80 text-slate-200"
                      }`}
                    >
                      <div className="mb-1 font-mono text-[10px] uppercase text-slate-500">
                        {m.role === "user" ? "You" : "Senior Engineer"}
                      </div>
                      <p className="whitespace-pre-wrap">{m.content}</p>
                    </div>
                  ))}
                  <div ref={bottomRef} />
                </div>

                <form onSubmit={(e) => void handleSendChat(e)} className="border-t border-slate-800 p-2.5">
                  <div className="flex gap-1.5">
                    <input
                      value={input}
                      onChange={(e) => setInput(e.target.value)}
                      placeholder="Ask your senior engineer..."
                      className="flex-1 rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-amber-500 focus:outline-none"
                    />
                    <button
                      type="submit"
                      disabled={sending || !input.trim()}
                      className="rounded bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-400 disabled:opacity-50"
                    >
                      <Send className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </form>
              </div>
            ) : (
              <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-3 text-xs">
                {/* Investigation Notes */}
                <section className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 space-y-2">
                  <h4 className="font-semibold text-slate-200">2. Investigation Notes</h4>
                  <textarea
                    rows={3}
                    value={invNotes}
                    onChange={(e) => setInvNotes(e.target.value)}
                    placeholder="What did you observe in the codebase?"
                    className="w-full rounded border border-slate-700 bg-slate-900 p-2 text-xs text-slate-100"
                  />
                  <button
                    onClick={() => void handleSaveInvestigation()}
                    disabled={workflowBusy || invNotes.trim().length < 5}
                    className="rounded bg-slate-800 px-3 py-1.5 font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-50"
                  >
                    Save Investigation
                  </button>
                </section>

                {/* Implementation Plan */}
                <form onSubmit={(e) => void handleSubmitPlan(e)} className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 space-y-2">
                  <div className="flex items-center justify-between">
                    <h4 className="font-semibold text-slate-200">3. Implementation Plan</h4>
                    {taskDetail?.plans[0]?.mentor_approved && (
                      <span className="text-[11px] text-emerald-400">Approved ✓</span>
                    )}
                  </div>
                  <input
                    value={planUnderstanding}
                    onChange={(e) => setPlanUnderstanding(e.target.value)}
                    placeholder="Problem understanding..."
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-xs text-slate-100"
                    required
                  />
                  <input
                    value={planCause}
                    onChange={(e) => setPlanCause(e.target.value)}
                    placeholder="Likely root cause..."
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-xs text-slate-100"
                    required
                  />
                  <input
                    value={planSolution}
                    onChange={(e) => setPlanSolution(e.target.value)}
                    placeholder="Proposed solution..."
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-xs text-slate-100"
                    required
                  />
                  <input
                    value={planTesting}
                    onChange={(e) => setPlanTesting(e.target.value)}
                    placeholder="How will you verify it?"
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-xs text-slate-100"
                    required
                  />
                  <button
                    type="submit"
                    disabled={workflowBusy}
                    className="rounded bg-amber-500 px-3 py-1.5 font-semibold text-slate-950 hover:bg-amber-400 disabled:opacity-50"
                  >
                    Submit Plan for Review
                  </button>
                  {taskDetail?.plans[0]?.mentor_feedback && (
                    <p className="text-[11px] text-slate-300">{taskDetail.plans[0].mentor_feedback}</p>
                  )}
                </form>

                {/* Latest Test Output */}
                <section className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 space-y-2">
                  <div className="flex items-center justify-between">
                    <h4 className="flex items-center gap-1.5 font-semibold text-slate-200">
                      <Terminal className="h-3.5 w-3.5 text-amber-400" />
                      5. Test Results
                    </h4>
                    {latestTest && (
                      <span className={latestTest.passed ? "text-emerald-400" : "text-rose-400"}>
                        {latestTest.passed ? "PASSED" : "FAILED"}
                      </span>
                    )}
                  </div>
                  {latestTest ? (
                    <pre className="max-h-32 overflow-auto rounded bg-slate-900 p-2 font-mono text-[11px] text-slate-300">
                      {latestTest.output_summary}
                    </pre>
                  ) : (
                    <p className="text-slate-500">No tests run yet. Click Run Tests in the top bar.</p>
                  )}
                </section>

                {/* Submit for Code Review */}
                <form onSubmit={(e) => void handleSubmitForReview(e)} className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 space-y-2">
                  <h4 className="font-semibold text-slate-200">6. Submit for Code Review</h4>
                  <input
                    value={subSummary}
                    onChange={(e) => setSubSummary(e.target.value)}
                    placeholder="Summary of changes..."
                    className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-xs text-slate-100"
                    required
                  />
                  <textarea
                    rows={2}
                    value={subExplanation}
                    onChange={(e) => setSubExplanation(e.target.value)}
                    placeholder="Explain why your fix works..."
                    className="w-full rounded border border-slate-700 bg-slate-900 p-2 text-xs text-slate-100"
                    required
                  />
                  <button
                    type="submit"
                    disabled={workflowBusy}
                    className="rounded bg-emerald-500 px-3 py-1.5 font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
                  >
                    Submit Implementation
                  </button>
                  {latestReview && (
                    <div className="rounded border border-slate-800 bg-slate-900 p-2 text-[11px]">
                      <span className="font-semibold uppercase text-amber-300">
                        Review: {latestReview.overall_outcome}
                      </span>
                      <p className="mt-1 text-slate-300">{latestReview.recommended_next_action}</p>
                    </div>
                  )}
                </form>

                {/* Teach-back & Completion */}
                <section className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 space-y-2">
                  <div className="flex items-center justify-between">
                    <h4 className="font-semibold text-slate-200">7. Teach-back &amp; Complete</h4>
                    {latestTb?.passed && <span className="text-emerald-400">Passed ✓</span>}
                  </div>
                  {!latestTb ? (
                    <button
                      onClick={() => void handleStartTeachBack()}
                      disabled={workflowBusy}
                      className="rounded bg-slate-800 px-3 py-1.5 font-medium text-slate-200 hover:bg-slate-700"
                    >
                      Generate Teach-back Questions
                    </button>
                  ) : (
                    <div className="space-y-2">
                      {latestTb.questions.map((q, idx) => (
                        <div key={idx} className="space-y-1">
                          <p className="text-slate-300">{idx + 1}. {q}</p>
                          <input
                            value={tbAnswers[idx] ?? ""}
                            onChange={(e) => {
                              const next = [...tbAnswers];
                              next[idx] = e.target.value;
                              setTbAnswers(next);
                            }}
                            placeholder="Your explanation..."
                            className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-slate-100"
                          />
                        </div>
                      ))}
                      <div className="flex gap-2">
                        <button
                          onClick={() => void handleEvaluateTeachBack()}
                          disabled={workflowBusy}
                          className="rounded bg-amber-500 px-3 py-1.5 font-semibold text-slate-950"
                        >
                          Submit Answers
                        </button>
                        {latestReview?.overall_outcome === "approved" && latestTb.passed && (
                          <button
                            onClick={() => void handleCompleteTask()}
                            disabled={workflowBusy}
                            className="rounded bg-emerald-500 px-3 py-1.5 font-semibold text-slate-950"
                          >
                            Complete Ticket
                          </button>
                        )}
                      </div>
                    </div>
                  )}
                </section>
              </div>
            )}
          </aside>
        )}
      </div>

      {/* Persistent Bottom Status Bar */}
      <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-800 bg-slate-900/90 px-4 py-2 text-xs">
        <div className="flex flex-wrap items-center gap-4">
          <span className="font-mono font-semibold text-amber-400">
            {nextAction ? `Step ${nextAction.stage_number} of 7 · ${nextAction.stage_title}` : "Ready"}
          </span>
          <span className="flex items-center gap-1 text-slate-400">
            {latestTest ? (
              latestTest.passed ? (
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
              ) : (
                <XCircle className="h-3.5 w-3.5 text-rose-400" />
              )
            ) : (
              <AlertTriangle className="h-3.5 w-3.5 text-slate-500" />
            )}
            Tests: {latestTest ? (latestTest.passed ? "Passing" : "Failing") : "Not run"}
          </span>
          <span className="text-slate-400">
            Review: {latestReview ? latestReview.overall_outcome : "Pending"}
          </span>
        </div>

        <div className="flex items-center gap-3">
          {nextAction && (
            <>
              <span className="hidden text-slate-300 lg:inline">{nextAction.next_action}</span>
              <button
                onClick={handleNextActionCTA}
                className="inline-flex items-center gap-1.5 rounded bg-amber-500 px-3 py-1 text-xs font-semibold text-slate-950 hover:bg-amber-400"
              >
                <Sparkles className="h-3 w-3" />
                {nextAction.cta_label}
              </button>
            </>
          )}
        </div>
      </footer>
    </div>
  );
}
