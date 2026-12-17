import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ChevronDown,
  ChevronRight,
  Code2,
  Copy,
  Eye,
  FileCode2,
  Folder,
  FolderPlus,
  GitBranch,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  RefreshCw,
  Search,
  Send,
  ShieldAlert,
  Sparkles,
  Trash2,
} from "lucide-react";
import { forgeApi } from "../api/client";
import type {
  CodeReviewResult,
  ContextDebugInfo,
  FileContent,
  GitStatus,
  MentorMessage,
  SearchMatch,
  TokenUsageSummary,
  TreeNode,
  WorkspaceRegistration,
} from "../types/forge";

interface MentorWorkspaceProps {
  geminiConfigured: boolean;
  messages: MentorMessage[];
  onMessageSent: (newMessages: MentorMessage[]) => void;
}

export function MentorWorkspace({
  geminiConfigured,
  messages,
  onMessageSent,
}: MentorWorkspaceProps) {
  // Panel visibility
  const [showLeft, setShowLeft] = useState(true);
  const [showRight, setShowRight] = useState(true);

  // Left panel tabs & workspace state
  const [leftTab, setLeftTab] = useState<"files" | "search" | "git">("files");
  const [workspaces, setWorkspaces] = useState<WorkspaceRegistration[]>([]);
  const [activeWs, setActiveWs] = useState<WorkspaceRegistration | null>(null);
  const [showAddWs, setShowAddWs] = useState(false);
  const [newWsName, setNewWsName] = useState("");
  const [newWsPath, setNewWsPath] = useState("");
  const [tree, setTree] = useState<TreeNode | null>(null);
  const [expandedDirs, setExpandedDirs] = useState<Set<string>>(new Set(["."]));

  // Search & Git
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchMatch[]>([]);
  const [gitStatus, setGitStatus] = useState<GitStatus | null>(null);
  const [gitDiffText, setGitDiffText] = useState<string | null>(null);

  // Central code viewer
  const [openFile, setOpenFile] = useState<FileContent | null>(null);
  const [centerMode, setCenterMode] = useState<"file" | "diff">("file");
  const [wsError, setWsError] = useState<string | null>(null);

  // Right panel: Mentor chat & Code Review
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const [lastUsage, setLastUsage] = useState<TokenUsageSummary | null>(null);
  const [contextDebug, setContextDebug] = useState<ContextDebugInfo | null>(null);
  const [showContext, setShowContext] = useState(false);
  const [reviewResult, setReviewResult] = useState<CodeReviewResult | null>(null);
  const [reviewing, setReviewing] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const loadWorkspaceData = useCallback(async (ws: WorkspaceRegistration) => {
    try {
      const [t, gs] = await Promise.all([
        forgeApi.getWorkspaceTree(ws.id),
        forgeApi.getGitStatus(ws.id),
      ]);
      setTree(t);
      setGitStatus(gs);
      setWsError(null);
    } catch (err) {
      setWsError(err instanceof Error ? err.message : "Failed to load workspace.");
    }
  }, []);

  const refreshWorkspaces = useCallback(async () => {
    try {
      const list = await forgeApi.getWorkspaces();
      setWorkspaces(list);
      const current = list.find((w) => w.is_active) ?? list[0] ?? null;
      setActiveWs(current);
      if (current) {
        await loadWorkspaceData(current);
      } else {
        setTree(null);
        setGitStatus(null);
      }
    } catch {
      // ignore initial load error if backend offline
    }
  }, [loadWorkspaceData]);

  useEffect(() => {
    void refreshWorkspaces();
  }, [refreshWorkspaces]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  const handleRegisterWs = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWsName.trim() || !newWsPath.trim()) return;
    setWsError(null);
    try {
      await forgeApi.registerWorkspace(newWsName.trim(), newWsPath.trim());
      setNewWsName("");
      setNewWsPath("");
      setShowAddWs(false);
      await refreshWorkspaces();
    } catch (err) {
      setWsError(err instanceof Error ? err.message : "Failed to register workspace.");
    }
  };

  const handleOpenFile = async (relPath: string) => {
    if (!activeWs) return;
    setWsError(null);
    setReviewResult(null);
    try {
      const data = await forgeApi.readWorkspaceFile(activeWs.id, relPath);
      setOpenFile(data);
      setCenterMode("file");
    } catch (err) {
      setWsError(err instanceof Error ? err.message : "Could not read file.");
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWs || !searchQuery.trim()) return;
    const res = await forgeApi.searchWorkspace(activeWs.id, searchQuery.trim());
    setSearchResults(res);
  };

  const handleViewDiff = async (relPath?: string) => {
    if (!activeWs) return;
    const diff = await forgeApi.getGitDiff(activeWs.id, relPath);
    setGitDiffText(diff.diff_text || "No uncommitted changes.");
    setCenterMode("diff");
  };

  const handleRunReview = async (targetType: "file" | "git_diff") => {
    if (!activeWs) return;
    if (targetType === "file" && !openFile) return;
    setReviewing(true);
    setWsError(null);
    try {
      const res = await forgeApi.reviewWorkspaceCode(activeWs.id, {
        target_type: targetType,
        rel_path: targetType === "file" ? openFile?.rel_path : undefined,
      });
      setReviewResult(res);
      setShowRight(true);
    } catch (err) {
      setWsError(err instanceof Error ? err.message : "Code review failed.");
    } finally {
      setReviewing(false);
    }
  };

  const handleSendChat = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || sending) return;
    setSending(true);
    setChatError(null);
    try {
      const result = await forgeApi.sendChat(trimmed);
      setInput("");
      setLastUsage(result.token_usage);
      setContextDebug(result.context_debug);
      onMessageSent([...messages, result.user_message, result.mentor_message]);
    } catch (err) {
      setChatError(err instanceof Error ? err.message : "Failed to reach mentor.");
    } finally {
      setSending(false);
    }
  };

  const toggleDir = (relPath: string) => {
    setExpandedDirs((prev) => {
      const next = new Set(prev);
      if (next.has(relPath)) next.delete(relPath);
      else next.add(relPath);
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
            className="flex w-full items-center gap-1.5 rounded py-1 pr-2 text-left text-xs text-slate-300 hover:bg-slate-800/60"
          >
            {isOpen ? (
              <ChevronDown className="h-3.5 w-3.5 shrink-0 text-slate-500" />
            ) : (
              <ChevronRight className="h-3.5 w-3.5 shrink-0 text-slate-500" />
            )}
            <Folder className="h-3.5 w-3.5 shrink-0 text-amber-400/80" />
            <span className="truncate">{node.name}</span>
          </button>
          {isOpen && node.children.map((ch) => renderTree(ch, depth + 1))}
        </div>
      );
    }
    return (
      <button
        key={node.rel_path}
        onClick={() => void handleOpenFile(node.rel_path)}
        style={{ paddingLeft: `${depth * 12 + 22}px` }}
        className={`flex w-full items-center gap-1.5 rounded py-1 pr-2 text-left text-xs transition ${
          openFile?.rel_path === node.rel_path && centerMode === "file"
            ? "bg-amber-500/15 text-amber-300"
            : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
        }`}
      >
        <FileCode2 className="h-3.5 w-3.5 shrink-0 text-sky-400/80" />
        <span className="truncate">{node.name}</span>
      </button>
    );
  };

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col gap-3">
      {/* Top Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-900/60 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowLeft((v) => !v)}
            className="rounded border border-slate-700 p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
            title="Toggle Repository Panel"
          >
            {showLeft ? <PanelLeftClose className="h-4 w-4" /> : <PanelLeftOpen className="h-4 w-4" />}
          </button>
          <span className="text-sm font-semibold text-slate-100">Engineering Workspace</span>
          {activeWs && (
            <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs text-amber-300">
              {activeWs.name}
            </span>
          )}
          {gitStatus?.is_git_repo && (
            <span className="inline-flex items-center gap-1 rounded bg-slate-800 px-2 py-0.5 font-mono text-xs text-emerald-300">
              <GitBranch className="h-3 w-3" /> {gitStatus.branch}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {activeWs && openFile && (
            <button
              onClick={() => void handleRunReview("file")}
              disabled={reviewing}
              className="rounded border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-xs font-medium text-amber-300 hover:bg-amber-500/20 disabled:opacity-50"
            >
              {reviewing ? "Reviewing..." : "Review Current File"}
            </button>
          )}
          {activeWs && gitStatus?.is_git_repo && (
            <button
              onClick={() => void handleRunReview("git_diff")}
              disabled={reviewing}
              className="rounded border border-sky-500/40 bg-sky-500/10 px-2.5 py-1 text-xs font-medium text-sky-300 hover:bg-sky-500/20 disabled:opacity-50"
            >
              Review Git Diff
            </button>
          )}
          <button
            onClick={() => setShowRight((v) => !v)}
            className="rounded border border-slate-700 p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
            title="Toggle Mentor Panel"
          >
            {showRight ? <PanelRightClose className="h-4 w-4" /> : <PanelRightOpen className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {wsError && (
        <div className="flex items-center gap-2 rounded-md border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
          <ShieldAlert className="h-4 w-4 shrink-0 text-rose-400" />
          <span>{wsError}</span>
        </div>
      )}

      {/* 3-Panel Body */}
      <div className="flex min-h-0 flex-1 gap-3">
        {/* LEFT PANEL: Workspaces, Tree, Search, Git */}
        {showLeft && (
          <div className="flex w-72 shrink-0 flex-col rounded-lg border border-slate-800 bg-slate-900/60">
            <div className="border-b border-slate-800 p-2.5 space-y-2">
              <div className="flex items-center gap-1.5">
                <select
                  value={activeWs?.id ?? ""}
                  onChange={async (e) => {
                    const id = Number(e.target.value);
                    if (!id) return;
                    await forgeApi.activateWorkspace(id);
                    await refreshWorkspaces();
                  }}
                  className="flex-1 truncate rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-200"
                >
                  <option value="">Select workspace...</option>
                  {workspaces.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name}
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => setShowAddWs((v) => !v)}
                  className="rounded border border-slate-700 p-1 text-slate-300 hover:bg-slate-800"
                  title="Register local directory"
                >
                  <FolderPlus className="h-3.5 w-3.5" />
                </button>
                {activeWs && (
                  <>
                    <button
                      onClick={() => void loadWorkspaceData(activeWs)}
                      className="rounded border border-slate-700 p-1 text-slate-300 hover:bg-slate-800"
                      title="Refresh tree"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                    </button>
                    <button
                      onClick={async () => {
                        await forgeApi.removeWorkspace(activeWs.id);
                        await refreshWorkspaces();
                      }}
                      className="rounded border border-slate-700 p-1 text-rose-400 hover:bg-slate-800"
                      title="Unregister workspace"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </>
                )}
              </div>

              {showAddWs && (
                <form onSubmit={handleRegisterWs} className="space-y-1.5 pt-1">
                  <input
                    required
                    value={newWsName}
                    onChange={(e) => setNewWsName(e.target.value)}
                    placeholder="Workspace name (e.g. ml-pipeline)"
                    className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-100"
                  />
                  <input
                    required
                    value={newWsPath}
                    onChange={(e) => setNewWsPath(e.target.value)}
                    placeholder="C:/Users/.../project"
                    className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-xs text-slate-100"
                  />
                  <button
                    type="submit"
                    className="w-full rounded bg-amber-500 py-1 text-xs font-medium text-slate-950 hover:bg-amber-400"
                  >
                    Register Local Directory
                  </button>
                </form>
              )}

              <div className="grid grid-cols-3 gap-1 text-[11px]">
                {(["files", "search", "git"] as const).map((tab) => (
                  <button
                    key={tab}
                    onClick={() => setLeftTab(tab)}
                    className={`rounded py-1 font-medium capitalize ${
                      leftTab === tab
                        ? "bg-slate-800 text-amber-300"
                        : "text-slate-400 hover:bg-slate-800/40"
                    }`}
                  >
                    {tab}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-2">
              {leftTab === "files" && (
                tree ? (
                  renderTree(tree)
                ) : (
                  <p className="p-3 text-xs text-slate-500">
                    Register a local project directory to browse source files.
                  </p>
                )
              )}

              {leftTab === "search" && (
                <div className="space-y-2">
                  <form onSubmit={handleSearch} className="flex gap-1.5">
                    <input
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search symbol or text..."
                      className="flex-1 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-100"
                    />
                    <button
                      type="submit"
                      className="rounded bg-slate-800 p-1.5 text-slate-200 hover:bg-slate-700"
                    >
                      <Search className="h-3.5 w-3.5" />
                    </button>
                  </form>
                  <div className="space-y-1.5">
                    {searchResults.map((m, i) => (
                      <button
                        key={i}
                        onClick={() => void handleOpenFile(m.rel_path)}
                        className="w-full rounded border border-slate-800 bg-slate-950/60 p-2 text-left text-xs hover:bg-slate-800/50"
                      >
                        <p className="truncate font-mono text-[11px] text-amber-300">
                          {m.rel_path}:{m.line_number}
                        </p>
                        <p className="truncate font-mono text-[11px] text-slate-300">
                          {m.line_text}
                        </p>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {leftTab === "git" && (
                <div className="space-y-3 text-xs">
                  {!gitStatus?.is_git_repo ? (
                    <p className="p-2 text-slate-500">Not a Git repository.</p>
                  ) : (
                    <>
                      <button
                        onClick={() => void handleViewDiff()}
                        className="w-full rounded border border-slate-700 bg-slate-800 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                      >
                        View Full Working Diff
                      </button>
                      {gitStatus.modified.length > 0 && (
                        <div>
                          <p className="font-semibold text-amber-300">Modified</p>
                          {gitStatus.modified.map((f) => (
                            <button
                              key={f}
                              onClick={() => void handleViewDiff(f)}
                              className="block w-full truncate py-0.5 text-left font-mono text-[11px] text-slate-300 hover:text-amber-300"
                            >
                              M {f}
                            </button>
                          ))}
                        </div>
                      )}
                      {gitStatus.untracked.length > 0 && (
                        <div>
                          <p className="font-semibold text-emerald-300">Untracked</p>
                          {gitStatus.untracked.map((f) => (
                            <button
                              key={f}
                              onClick={() => void handleOpenFile(f)}
                              className="block w-full truncate py-0.5 text-left font-mono text-[11px] text-slate-400 hover:text-slate-200"
                            >
                              ? {f}
                            </button>
                          ))}
                        </div>
                      )}
                      {gitStatus.recent_commits.length > 0 && (
                        <div>
                          <p className="font-semibold text-slate-300">Recent Commits</p>
                          <ul className="mt-1 space-y-1 font-mono text-[11px] text-slate-400">
                            {gitStatus.recent_commits.slice(0, 6).map((c, i) => (
                              <li key={i} className="truncate">{c}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {/* CENTRAL PANEL: Code Viewer / AST / Notebook / Git Diff */}
        <div className="flex min-w-0 flex-1 flex-col rounded-lg border border-slate-800 bg-slate-900/60">
          <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2 text-xs">
            <div className="flex items-center gap-2 truncate">
              <Code2 className="h-4 w-4 shrink-0 text-sky-400" />
              <span className="truncate font-mono text-slate-200">
                {centerMode === "diff"
                  ? "Git Diff"
                  : openFile?.rel_path ?? "No file selected"}
              </span>
              {openFile && centerMode === "file" && (
                <span className="text-slate-500">
                  {openFile.total_lines} lines · {openFile.language}
                </span>
              )}
            </div>
            {openFile && centerMode === "file" && (
              <button
                onClick={() => void navigator.clipboard.writeText(openFile.content)}
                className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-300 hover:bg-slate-800"
              >
                <Copy className="h-3 w-3" /> Copy
              </button>
            )}
          </div>

          <div className="flex-1 overflow-auto p-3">
            {centerMode === "diff" ? (
              <pre className="font-mono text-xs leading-5 text-slate-200 whitespace-pre-wrap">
                {gitDiffText ?? ""}
              </pre>
            ) : !openFile ? (
              <div className="flex h-full flex-col items-center justify-center text-center text-xs text-slate-500">
                <FileCode2 className="h-8 w-8 text-slate-600" />
                <p className="mt-2">Select a file from the explorer to inspect source code &amp; AST.</p>
              </div>
            ) : (
              <div className="space-y-4">
                {openFile.ast_summary && (
                  <div className="rounded border border-slate-800 bg-slate-950/70 p-2.5 text-xs">
                    {openFile.ast_summary.syntax_error ? (
                      <p className="text-rose-400">
                        AST Syntax Error: {openFile.ast_summary.syntax_error}
                      </p>
                    ) : (
                      <div className="flex flex-wrap gap-3 text-slate-300">
                        <span>
                          <strong className="text-amber-300">Classes:</strong>{" "}
                          {openFile.ast_summary.classes.map((c) => `${c.name}(L${c.line_start})`).join(", ") || "none"}
                        </span>
                        <span>
                          <strong className="text-sky-300">Functions:</strong>{" "}
                          {openFile.ast_summary.functions.map((f) => `${f.name}(L${f.line_start})`).join(", ") || "none"}
                        </span>
                      </div>
                    )}
                  </div>
                )}

                {openFile.notebook_cells.length > 0 ? (
                  <div className="space-y-3">
                    {openFile.notebook_cells.map((cell, idx) => (
                      <div
                        key={idx}
                        className="rounded border border-slate-800 bg-slate-950/70 p-3"
                      >
                        <span className="font-mono text-[10px] uppercase text-amber-300">
                          Cell {idx + 1} · {cell.cell_type}
                        </span>
                        <pre className="mt-1.5 font-mono text-xs text-slate-200 whitespace-pre-wrap">
                          {cell.source}
                        </pre>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="font-mono text-xs leading-5">
                    {openFile.content.split("\n").map((line, idx) => (
                      <div key={idx} className="flex hover:bg-slate-800/40">
                        <span className="w-10 shrink-0 select-none pr-3 text-right text-slate-600">
                          {idx + 1}
                        </span>
                        <span className="whitespace-pre text-slate-200">{line}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* RIGHT PANEL: AI Mentor Chat & Code Review */}
        {showRight && (
          <div className="flex w-96 shrink-0 flex-col rounded-lg border border-slate-800 bg-slate-900/60">
            <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2.5">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                Senior Mentor
              </span>
              <div className="flex items-center gap-2">
                {contextDebug && (
                  <button
                    type="button"
                    onClick={() => setShowContext((v) => !v)}
                    className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-0.5 text-[11px] text-sky-300 hover:bg-slate-800"
                  >
                    <Eye className="h-3 w-3" /> ~{contextDebug.estimated_tokens}t
                  </button>
                )}
                {lastUsage && (
                  <span className="font-mono text-[11px] text-slate-400">
                    {lastUsage.total_tokens} tok
                  </span>
                )}
              </div>
            </div>

            {!geminiConfigured && (
              <div className="mx-3 mt-3 flex items-start gap-2 rounded border border-amber-500/40 bg-amber-500/10 p-2.5 text-[11px] text-amber-200">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                <span>
                  Set <code>GEMINI_API_KEY</code> in <code>.env</code> for live AI mentoring.
                </span>
              </div>
            )}

            {showContext && contextDebug && (
              <div className="mx-3 mt-2 rounded border border-sky-500/30 bg-sky-950/20 p-2 text-[11px] text-slate-300">
                Included: {contextDebug.included_categories.join(", ")}
              </div>
            )}

            {reviewResult && (
              <div className="mx-3 mt-3 max-h-52 overflow-y-auto rounded border border-amber-500/30 bg-slate-950 p-3 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-amber-300">Code Review</span>
                  <button
                    onClick={() => setReviewResult(null)}
                    className="text-[11px] text-slate-500 hover:text-slate-300"
                  >
                    Dismiss
                  </button>
                </div>
                <p className="text-slate-200">{reviewResult.summary}</p>
                {reviewResult.issues.map((iss, i) => (
                  <p key={i} className="text-rose-300">
                    [{iss.severity}] {iss.location}: {iss.description}
                  </p>
                ))}
                {reviewResult.questions_for_learner.length > 0 && (
                  <p className="text-sky-300">
                    Question: {reviewResult.questions_for_learner[0]}
                  </p>
                )}
              </div>
            )}

            <div className="flex-1 space-y-3 overflow-y-auto p-3">
              {messages.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center text-center text-xs text-slate-400">
                  <Sparkles className="h-6 w-6 text-amber-400" />
                  <p className="mt-2">Ask about the active repository or your current task.</p>
                </div>
              ) : (
                messages.map((msg) => {
                  const isUser = msg.role === "user";
                  return (
                    <div
                      key={msg.id}
                      className={`rounded-lg border p-2.5 text-xs ${
                        isUser
                          ? "ml-6 border-amber-500/30 bg-amber-500/10 text-slate-100"
                          : "mr-4 border-slate-800 bg-slate-950/80 text-slate-200"
                      }`}
                    >
                      <div className="mb-1 flex items-center gap-1.5 text-[10px] text-slate-400">
                        <span className="font-mono uppercase">
                          {isUser ? "You" : "Mentor"}
                        </span>
                        {msg.teaching_level && (
                          <span className="rounded bg-slate-800 px-1 py-0.5 text-amber-300">
                            {msg.teaching_level}
                          </span>
                        )}
                      </div>
                      <div className="whitespace-pre-wrap leading-relaxed">{msg.content}</div>
                    </div>
                  );
                })
              )}
              <div ref={bottomRef} />
            </div>

            {chatError && (
              <div className="mx-3 mb-2 rounded border border-rose-500/40 bg-rose-500/10 px-2.5 py-1.5 text-[11px] text-rose-300">
                {chatError}
              </div>
            )}

            <form onSubmit={handleSendChat} className="flex gap-2 border-t border-slate-800 p-3">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask about code, diff, or next step..."
                className="flex-1 rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-amber-500 focus:outline-none"
                disabled={sending}
              />
              <button
                type="submit"
                disabled={sending || !input.trim()}
                className="rounded bg-amber-500 px-3 py-1.5 text-xs font-medium text-slate-950 hover:bg-amber-400 disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
}
