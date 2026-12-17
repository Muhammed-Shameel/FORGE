export interface HealthStatus {
  status: string;
  app_name: string;
  version: string;
  database_ok: boolean;
  gemini_configured: boolean;
  gemini_model: string;
}

export interface SafeSettings {
  gemini_configured: boolean;
  gemini_model: string;
  gemini_timeout_seconds: number;
  mentor_recent_history_limit: number;
  prompt_version: string;
}

export interface ConnectionTestResult {
  ok: boolean;
  model_name: string;
  message: string;
  total_tokens: number;
}

export interface MentorMessage {
  id: number;
  role: "user" | "mentor";
  content: string;
  teaching_level: string | null;
  hint_level: number | null;
  next_focus: string | null;
  model_name: string | null;
  prompt_version: string | null;
  created_at: string;
}

export interface TokenUsageSummary {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

export interface ContextDebugInfo {
  active_domain: string;
  included_categories: string[];
  historical_messages_included: number;
  historical_messages_excluded: number;
  episodic_memories_included: number;
  episodic_memories_excluded: number;
  excluded_domains: string[];
  estimated_tokens: number;
  assembled_context_preview: string;
}

export interface ChatResponse {
  user_message: MentorMessage;
  mentor_message: MentorMessage;
  token_usage: TokenUsageSummary;
  context_debug: ContextDebugInfo | null;
}

export interface LearnerProfile {
  id: number;
  display_name: string;
  background: string;
  programming_experience: string;
  technical_interests: string;
  learning_objectives: string;
  long_term_goals: string;
  preferred_teaching_approach: string;
  current_engineering_level: string;
  updated_at: string;
}

export interface Skill {
  id: number;
  slug: string;
  name: string;
  category: string;
  proficiency_state: string;
  confidence_level: number;
  demonstrated_competencies: string[];
  known_weaknesses: string[];
  last_assessed_at: string | null;
  successful_demonstrations: number;
  failed_attempts: number;
  revision_priority: number;
}

export interface AssessmentEvidence {
  id: number;
  skill_id: number;
  session_id: number | null;
  task_id: number | null;
  evidence_type: string;
  assistance_level: string;
  outcome: string;
  summary: string;
  source: string;
  created_at: string;
}

export interface EpisodicMemory {
  id: number;
  session_id: number | null;
  task_id: number | null;
  domain: string;
  event_type: string;
  description: string;
  outcome: string;
  skill_refs: string[];
  source: string;
  is_corrected: boolean;
  created_at: string;
}

export interface SemanticMemory {
  id: number;
  domain: string;
  statement: string;
  confidence: number;
  source: string;
  supporting_event_ids: number[];
  updated_at: string;
}

export interface ActiveTask {
  id: number;
  title: string;
  domain: string;
  stage: string;
  status: string;
  completed_steps: string[];
  outstanding_requirements: string[];
  relevant_files: string[];
  previous_attempts: string[];
  mentor_feedback: string;
  next_expected_action: string;
  created_at: string;
  updated_at: string;
}

export interface LearningSession {
  id: number;
  status: string;
  started_at: string;
  ended_at: string | null;
  active_task_id: number | null;
  active_task_title: string | null;
  summary: string | null;
  key_outcomes: string[];
  unresolved_questions: string[];
  next_action: string | null;
}

export interface SessionStartResponse {
  session: LearningSession;
  greeting: string;
  resumed_from_previous: boolean;
}

export interface CurriculumTrack {
  id: number;
  code: string;
  name: string;
  description: string;
}

export interface CurriculumTopic {
  id: number;
  track_id: number;
  track_code: string;
  slug: string;
  name: string;
  skill_slug: string;
  difficulty_level: number;
  description: string;
  prerequisites: string[];
  prerequisites_met: boolean;
  missing_prerequisites: string[];
  recommended_difficulty: number;
}

export interface EngineeringTask {
  id: number;
  ticket_key: string;
  title: string;
  short_description: string;
  engineering_scenario: string;
  role_context: string;
  technical_domain: string;
  track_code: string;
  topic_slug: string | null;
  difficulty: number;
  difficulty_label: string;
  learning_objectives: string[];
  prerequisites: string[];
  background_info: string;
  required_investigation: string[];
  documentation_refs: string[];
  relevant_files: string[];
  implementation_requirements: string[];
  constraints: string[];
  acceptance_criteria: string[];
  expected_deliverables: string[];
  verification_instructions: string;
  estimated_effort: string;
  assessment_rubric: string[];
  status: string;
  current_stage: string;
  verified_requirements: string[];
  completion_percent: number;
  learner_notes: string;
  hints_used_count: number;
  max_hint_level_used: number;
  workflow_stage: string;
  assignment_category: string;
  starter_template_slug: string | null;
  workspace_id: number | null;
  workspace_path: string | null;
  run_instructions: string;
  next_action: NextAction | null;
  created_at: string;
  updated_at: string;
}

export interface NextAction {
  stage_number: number;
  stage_key: string;
  stage_title: string;
  objective: string;
  next_action: string;
  cta_label: string;
  cta_action: string;
  target_file: string | null;
}

export interface StartWorkingResult {
  task: EngineeringTask;
  workspace_id: number;
  workspace_path: string;
  vscode_opened: boolean;
  vscode_message: string;
}

export interface RunTestsResult {
  test_run: TaskTestRun;
  exit_code: number;
  timed_out: boolean;
}

export interface VSCodeStatus {
  available: boolean;
  executable_path: string | null;
  configured_path: string;
  source: string;
  message: string;
}

export interface VSCodeOpenResult {
  opened: boolean;
  workspace_path: string;
  executable_path: string | null;
  message: string;
}

export interface TaskPlan {
  id: number;
  task_id: number;
  investigation_notes: string;
  problem_understanding: string;
  likely_cause: string;
  files_to_modify: string[];
  proposed_solution: string;
  potential_risks: string;
  testing_plan: string;
  mentor_approved: boolean;
  mentor_feedback: string;
  follow_up_questions: string[];
  created_at: string;
}

export interface TaskTestRun {
  id: number;
  task_id: number;
  test_scope: string;
  passed: boolean;
  output_summary: string;
  learner_explanation: string;
  created_at: string;
}

export interface TaskTeachBack {
  id: number;
  task_id: number;
  questions: string[];
  learner_answers: string[];
  conceptual_score: number;
  accuracy_score: number;
  reasoning_score: number;
  passed: boolean;
  mentor_feedback: string;
  created_at: string;
}

export interface TaskHint {
  id: number;
  task_id: number;
  hint_level: number;
  hint_text: string;
  created_at: string;
}

export interface TaskReview {
  id: number;
  task_id: number;
  submission_id: number;
  overall_outcome: string;
  done_correctly: string[];
  problems_identified: string[];
  missing_requirements: string[];
  code_quality_notes: string[];
  improvement_suggestions: string[];
  understanding_questions: string[];
  recommended_next_action: string;
  created_at: string;
}

export interface TaskDetail {
  task: EngineeringTask;
  hints: TaskHint[];
  reviews: TaskReview[];
  plans: TaskPlan[];
  test_runs: TaskTestRun[];
  teach_backs: TaskTeachBack[];
}

export interface WorkspaceRegistration {
  id: number;
  name: string;
  root_path: string;
  is_active: boolean;
  excluded_dirs: string[];
  excluded_patterns: string[];
  max_file_bytes: number;
  last_indexed_at: string | null;
  created_at: string;
}

export interface TreeNode {
  name: string;
  rel_path: string;
  is_dir: boolean;
  size_bytes: number | null;
  children: TreeNode[];
}

export interface AstFunction {
  name: string;
  args: string[];
  return_annotation: string | null;
  docstring: string | null;
  line_start: number;
  line_end: number;
}

export interface AstClass {
  name: string;
  bases: string[];
  docstring: string | null;
  methods: AstFunction[];
  line_start: number;
  line_end: number;
}

export interface PythonAstSummary {
  imports: string[];
  functions: AstFunction[];
  classes: AstClass[];
  syntax_error: string | null;
}

export interface FileContent {
  rel_path: string;
  language: string;
  size_bytes: number;
  sha256_hash: string;
  total_lines: number;
  truncated: boolean;
  content: string;
  notebook_cells: { cell_type: string; source: string }[];
  ast_summary: PythonAstSummary | null;
}

export interface SearchMatch {
  rel_path: string;
  line_number: number;
  line_text: string;
  context_before: string[];
  context_after: string[];
}

export interface GitStatus {
  is_git_repo: boolean;
  branch: string | null;
  staged: string[];
  modified: string[];
  untracked: string[];
  recent_commits: string[];
}

export interface GitDiff {
  is_git_repo: boolean;
  rel_path: string | null;
  diff_text: string;
}

export interface CodeReviewResult {
  summary: string;
  positive_observations: string[];
  issues: {
    severity: string;
    location: string;
    description: string;
    why_it_matters: string;
  }[];
  suggested_improvements: string[];
  questions_for_learner: string[];
  overall_assessment: string;
}

export interface MentorStats {
  total_messages: number;
  user_messages: number;
  mentor_messages: number;
  total_api_calls: number;
  successful_api_calls: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_tokens: number;
}

export type NavSection =
  | "dashboard"
  | "workspace"
  | "tasks"
  | "profile"
  | "journal"
  | "settings";
