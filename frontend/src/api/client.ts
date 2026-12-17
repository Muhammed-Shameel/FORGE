import type {
  ActiveTask,
  AssessmentEvidence,
  ChatResponse,
  ConnectionTestResult,
  ContextDebugInfo,
  CurriculumTopic,
  CurriculumTrack,
  EngineeringTask,
  EpisodicMemory,
  HealthStatus,
  LearnerProfile,
  LearningSession,
  MentorMessage,
  MentorStats,
  SafeSettings,
  SemanticMemory,
  SessionStartResponse,
  Skill,
  TaskDetail,
  TaskHint,
  TaskPlan,
  TaskReview,
  TaskTeachBack,
  TaskTestRun,
  CodeReviewResult,
  FileContent,
  GitDiff,
  GitStatus,
  RunTestsResult,
  SearchMatch,
  StartWorkingResult,
  TreeNode,
  VSCodeOpenResult,
  VSCodeStatus,
  WorkspaceRegistration,
} from "../types/forge";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) {
        detail = body.detail;
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }

  return (await response.json()) as T;
}

export const forgeApi = {
  getHealth: () => request<HealthStatus>("/health"),
  getSettings: () => request<SafeSettings>("/settings"),
  testConnection: () =>
    request<ConnectionTestResult>("/settings/test-connection", {
      method: "POST",
    }),
  getHistory: (limit = 50) =>
    request<MentorMessage[]>(`/mentor/history?limit=${limit}`),
  getStats: () => request<MentorStats>("/mentor/stats"),
  sendChat: (message: string) =>
    request<ChatResponse>("/mentor/chat", {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
  // Memory & Profile
  getProfile: () => request<LearnerProfile>("/memory/profile"),
  updateProfile: (patch: Partial<LearnerProfile>) =>
    request<LearnerProfile>("/memory/profile", {
      method: "PUT",
      body: JSON.stringify(patch),
    }),
  getSkills: () => request<Skill[]>("/memory/skills"),
  getSkillEvidence: (slug: string) =>
    request<AssessmentEvidence[]>(`/memory/skills/${slug}/evidence`),
  getEpisodicMemories: (limit = 50) =>
    request<EpisodicMemory[]>(`/memory/episodic?limit=${limit}`),
  correctEpisodicMemory: (
    eventId: number,
    patch: { description?: string; outcome?: string; domain?: string }
  ) =>
    request<EpisodicMemory>(`/memory/episodic/${eventId}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  getSemanticMemories: () => request<SemanticMemory[]>("/memory/semantic"),
  correctSemanticMemory: (memId: number, statement: string) =>
    request<SemanticMemory>(`/memory/semantic/${memId}`, {
      method: "PATCH",
      body: JSON.stringify({ statement }),
    }),
  getActiveTask: () => request<ActiveTask | null>("/memory/task"),
  getContextPreview: (prompt = "") =>
    request<ContextDebugInfo>(
      `/memory/context-preview?prompt=${encodeURIComponent(prompt)}`
    ),
  // Sessions
  getSessions: () => request<LearningSession[]>("/sessions"),
  getCurrentSession: () => request<LearningSession | null>("/sessions/current"),
  startSession: () =>
    request<SessionStartResponse>("/sessions/start", { method: "POST" }),
  endSession: (payload?: { unresolved_questions?: string[]; next_action?: string }) =>
    request<LearningSession>("/sessions/end", {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    }),
  resumeSession: () =>
    request<SessionStartResponse>("/sessions/resume", { method: "POST" }),
  // Curriculum & Engineering Tasks
  getTracks: () => request<CurriculumTrack[]>("/curriculum/tracks"),
  getTopics: (trackCode?: string) =>
    request<CurriculumTopic[]>(
      `/curriculum/topics${trackCode ? `?track_code=${encodeURIComponent(trackCode)}` : ""}`
    ),
  getTasks: () => request<EngineeringTask[]>("/tasks"),
  getTaskDetail: (taskId: number) => request<TaskDetail>(`/tasks/${taskId}`),
  generateTask: (payload: {
    topic_slug?: string;
    track_code?: string;
    allow_prerequisite_revision?: boolean;
  }) =>
    request<EngineeringTask>("/tasks/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  transitionTask: (taskId: number, to_status: string, reason = "") =>
    request<EngineeringTask>(`/tasks/${taskId}/transition`, {
      method: "POST",
      body: JSON.stringify({ to_status, reason }),
    }),
  updateTaskNotes: (taskId: number, learner_notes: string) =>
    request<EngineeringTask>(`/tasks/${taskId}/notes`, {
      method: "PATCH",
      body: JSON.stringify({ learner_notes }),
    }),
  requestHint: (
    taskId: number,
    payload: { hint_level?: number; allow_full_solution?: boolean; learner_question?: string }
  ) =>
    request<TaskHint>(`/tasks/${taskId}/hints`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  submitTask: (
    taskId: number,
    payload: {
      submission_summary: string;
      code_or_diff: string;
      verification_evidence_type: string;
      verification_output: string;
      learner_explanation: string;
    }
  ) =>
    request<TaskReview>(`/tasks/${taskId}/submit`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  saveInvestigation: (taskId: number, investigation_notes: string) =>
    request<EngineeringTask>(`/tasks/${taskId}/investigation`, {
      method: "POST",
      body: JSON.stringify({ investigation_notes }),
    }),
  submitPlan: (
    taskId: number,
    payload: {
      investigation_notes: string;
      problem_understanding: string;
      likely_cause: string;
      files_to_modify: string[];
      proposed_solution: string;
      potential_risks: string;
      testing_plan: string;
    }
  ) =>
    request<TaskPlan>(`/tasks/${taskId}/plan`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  recordTestRun: (
    taskId: number,
    payload: {
      test_scope: string;
      passed: boolean;
      output_summary: string;
      learner_explanation: string;
    }
  ) =>
    request<TaskTestRun>(`/tasks/${taskId}/tests`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  generateTeachBack: (taskId: number) =>
    request<TaskTeachBack>(`/tasks/${taskId}/teach-back/questions`, {
      method: "POST",
    }),
  evaluateTeachBack: (taskId: number, answers: string[]) =>
    request<TaskTeachBack>(`/tasks/${taskId}/teach-back/evaluate`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    }),
  startWorking: (taskId: number, openVscode = true) =>
    request<StartWorkingResult>(
      `/tasks/${taskId}/start-working?open_vscode=${openVscode ? "true" : "false"}`,
      { method: "POST" }
    ),
  runWorkspaceTests: (taskId: number) =>
    request<RunTestsResult>(`/tasks/${taskId}/run-tests`, {
      method: "POST",
    }),
  // Workspaces, Repo Explorer, Git & Code Review
  getWorkspaces: () => request<WorkspaceRegistration[]>("/workspace"),
  registerWorkspace: (name: string, root_path: string) =>
    request<WorkspaceRegistration>("/workspace", {
      method: "POST",
      body: JSON.stringify({ name, root_path }),
    }),
  activateWorkspace: (id: number) =>
    request<WorkspaceRegistration>(`/workspace/${id}/activate`, {
      method: "POST",
    }),
  removeWorkspace: (id: number) =>
    fetch(`/api/workspace/${id}`, { method: "DELETE" }),
  getWorkspaceTree: (id: number) =>
    request<TreeNode>(`/workspace/${id}/tree`),
  readWorkspaceFile: (id: number, path: string) =>
    request<FileContent>(`/workspace/${id}/file?path=${encodeURIComponent(path)}`),
  saveWorkspaceFile: (id: number, path: string, content: string) =>
    request<FileContent>(`/workspace/${id}/file`, {
      method: "PUT",
      body: JSON.stringify({ path, content }),
    }),
  getVSCodeStatus: () => request<VSCodeStatus>("/workspace/vscode/status"),
  configureVSCodePath: (executable_path: string) =>
    request<VSCodeStatus>("/workspace/vscode/config", {
      method: "PUT",
      body: JSON.stringify({ executable_path }),
    }),
  openInVSCode: (id: number) =>
    request<VSCodeOpenResult>(`/workspace/${id}/open-vscode`, {
      method: "POST",
    }),
  searchWorkspace: (id: number, q: string) =>
    request<SearchMatch[]>(`/workspace/${id}/search?q=${encodeURIComponent(q)}`),
  getGitStatus: (id: number) =>
    request<GitStatus>(`/workspace/${id}/git/status`),
  getGitDiff: (id: number, path?: string) =>
    request<GitDiff>(
      `/workspace/${id}/git/diff${path ? `?path=${encodeURIComponent(path)}` : ""}`
    ),
  reviewWorkspaceCode: (
    id: number,
    payload: { target_type: string; rel_path?: string; focus_question?: string }
  ) =>
    request<CodeReviewResult>(`/workspace/${id}/review`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
