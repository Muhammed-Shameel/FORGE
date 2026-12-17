import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardCheck,
  Lightbulb,
  Play,
  Plus,
  Send,
} from "lucide-react";
import { forgeApi } from "../api/client";
import type {
  CurriculumTopic,
  CurriculumTrack,
  EngineeringTask,
  TaskDetail,
} from "../types/forge";

const ACTIVE_STATUSES = new Set([
  "Assigned",
  "In Progress",
  "Under Review",
  "Changes Requested",
]);

const WORKFLOW_STAGES: { id: string; label: string }[] = [
  { id: "1_ticket_assignment", label: "1. Assign" },
  { id: "2_understanding", label: "2. Understand" },
  { id: "3_investigation", label: "3. Investigate" },
  { id: "4_planning", label: "4. Plan" },
  { id: "5_implementation", label: "5. Implement" },
  { id: "6_testing", label: "6. Test" },
  { id: "7_code_review", label: "7. Review" },
  { id: "8_revision", label: "8. Revise" },
  { id: "9_teach_back", label: "9. Teach-back" },
  { id: "10_final_assessment", label: "10. Assess" },
];

export function TaskBoardPage() {
  const [tasks, setTasks] = useState<EngineeringTask[]>([]);
  const [tracks, setTracks] = useState<CurriculumTrack[]>([]);
  const [topics, setTopics] = useState<CurriculumTopic[]>([]);
  const [selectedTopic, setSelectedTopic] = useState<string>("");
  const [selectedDetail, setSelectedDetail] = useState<TaskDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Submission form state
  const [subSummary, setSubSummary] = useState("");
  const [subCode, setSubCode] = useState("");
  const [subEvidenceType, setSubEvidenceType] = useState("test_execution");
  const [subOutput, setSubOutput] = useState("");
  const [subExplanation, setSubExplanation] = useState("");

  // Guided workflow tabs & forms
  const [workflowTab, setWorkflowTab] = useState<"plan" | "tests" | "submit" | "teachback">("plan");
  const [invNotes, setInvNotes] = useState("");
  const [planUnderstanding, setPlanUnderstanding] = useState("");
  const [planCause, setPlanCause] = useState("");
  const [planFiles, setPlanFiles] = useState("");
  const [planSolution, setPlanSolution] = useState("");
  const [planRisks, setPlanRisks] = useState("");
  const [planTesting, setPlanTesting] = useState("");

  const [testScope, setTestScope] = useState("");
  const [testPassed, setTestPassed] = useState(true);
  const [testOutput, setTestOutput] = useState("");
  const [testExplanation, setTestExplanation] = useState("");

  const [tbAnswers, setTbAnswers] = useState<string[]>([]);

  const loadBoard = async () => {
    const [tList, trList, topList] = await Promise.all([
      forgeApi.getTasks(),
      forgeApi.getTracks(),
      forgeApi.getTopics(),
    ]);
    setTasks(tList);
    setTracks(trList);
    setTopics(topList);

    const active = tList.find((t) => ACTIVE_STATUSES.has(t.status)) ?? tList[0];
    if (active) {
      const detail = await forgeApi.getTaskDetail(active.id);
      setSelectedDetail(detail);
    }
  };

  useEffect(() => {
    void loadBoard();
  }, []);

  const selectTask = async (taskId: number) => {
    setError(null);
    const detail = await forgeApi.getTaskDetail(taskId);
    setSelectedDetail(detail);
  };

  const handleGenerateTask = async () => {
    setBusy(true);
    setError(null);
    try {
      const created = await forgeApi.generateTask({
        topic_slug: selectedTopic || undefined,
      });
      await loadBoard();
      await selectTask(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Task generation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleTransition = async (taskId: number, toStatus: string) => {
    setBusy(true);
    setError(null);
    try {
      await forgeApi.transitionTask(taskId, toStatus);
      await loadBoard();
      await selectTask(taskId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "State transition failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleRequestHint = async (taskId: number) => {
    setBusy(true);
    setError(null);
    try {
      await forgeApi.requestHint(taskId, {});
      await selectTask(taskId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not fetch hint.");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDetail || !subSummary.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await forgeApi.submitTask(selectedDetail.task.id, {
        submission_summary: subSummary.trim(),
        code_or_diff: subCode,
        verification_evidence_type: subEvidenceType,
        verification_output: subOutput,
        learner_explanation: subExplanation,
      });
      setSubSummary("");
      setSubCode("");
      setSubOutput("");
      setSubExplanation("");
      await loadBoard();
      await selectTask(selectedDetail.task.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submission failed.");
    } finally {
      setBusy(false);
    }
  };

  const activeTask = tasks.find((t) => ACTIVE_STATUSES.has(t.status));
  const availableTasks = tasks.filter((t) => t.status === "Available");
  const completedTasks = tasks.filter((t) => t.status === "Completed");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">
            Engineering Task Board
          </h1>
          <p className="text-sm text-slate-400">
            Curriculum Tracks A–H · Adaptive Difficulty · Evidence-Gated Reviews
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedTopic}
            onChange={(e) => setSelectedTopic(e.target.value)}
            className="rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200"
          >
            <option value="">Recommended Topic (Auto)</option>
            {tracks.map((tr) => (
              <optgroup key={tr.code} label={`Track ${tr.code} — ${tr.name}`}>
                {topics
                  .filter((tp) => tp.track_code === tr.code)
                  .map((tp) => (
                    <option key={tp.slug} value={tp.slug}>
                      {tp.name} {tp.prerequisites_met ? "" : "(prereq missing)"}
                    </option>
                  ))}
              </optgroup>
            ))}
          </select>
          <button
            onClick={() => void handleGenerateTask()}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-md bg-amber-500 px-3 py-1.5 text-xs font-medium text-slate-950 hover:bg-amber-400 disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" />
            Generate Ticket
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-md border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Current Assignment Banner */}
      {activeTask && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="font-mono text-xs font-semibold text-amber-300">
                {activeTask.ticket_key} · {activeTask.status}
              </span>
              <h2 className="text-base font-semibold text-slate-100">
                {activeTask.title}
              </h2>
            </div>
            <div className="flex items-center gap-3 text-xs">
              <span className="rounded bg-slate-800 px-2 py-0.5 text-slate-300">
                {activeTask.difficulty_label}
              </span>
              <span className="font-mono text-emerald-400">
                {activeTask.completion_percent}% verified
              </span>
            </div>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            {activeTask.technical_domain} · {activeTask.current_stage}
          </p>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Left Column: Ticket Lists */}
        <div className="space-y-4">
          <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Available Tickets ({availableTasks.length})
            </h3>
            <div className="mt-2.5 space-y-2">
              {availableTasks.map((t) => (
                <button
                  key={t.id}
                  onClick={() => void selectTask(t.id)}
                  className={`w-full rounded border p-2.5 text-left text-xs transition ${
                    selectedDetail?.task.id === t.id
                      ? "border-amber-500/50 bg-slate-800/80"
                      : "border-slate-800 bg-slate-950/60 hover:bg-slate-800/40"
                  }`}
                >
                  <div className="flex items-center justify-between text-[11px] text-amber-300">
                    <span className="font-mono">{t.ticket_key}</span>
                    <span>{t.technical_domain}</span>
                  </div>
                  <p className="mt-1 font-medium text-slate-200">{t.title}</p>
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Completed ({completedTasks.length})
            </h3>
            {completedTasks.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No completed tickets yet.</p>
            ) : (
              <div className="mt-2 space-y-2">
                {completedTasks.map((t) => (
                  <button
                    key={t.id}
                    onClick={() => void selectTask(t.id)}
                    className="flex w-full items-center justify-between rounded border border-slate-800 bg-slate-950/60 p-2 text-left text-xs hover:bg-slate-800/40"
                  >
                    <span className="truncate text-slate-200">
                      {t.ticket_key}: {t.title}
                    </span>
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right 2 Columns: Task Detail, Hints, Submission & Reviews */}
        <div className="space-y-5 lg:col-span-2">
          {!selectedDetail ? (
            <div className="rounded-lg border border-dashed border-slate-800 p-8 text-center text-sm text-slate-400">
              Select a ticket or generate a new one to view details.
            </div>
          ) : (
            <>
              <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 text-xs">
                      <span className="font-mono font-semibold text-amber-300">
                        {selectedDetail.task.ticket_key}
                      </span>
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-slate-300">
                        {selectedDetail.task.status}
                      </span>
                      <span className="text-slate-400">
                        {selectedDetail.task.difficulty_label}
                      </span>
                    </div>
                    <h2 className="mt-1 text-lg font-semibold text-slate-100">
                      {selectedDetail.task.title}
                    </h2>
                    <p className="text-xs text-slate-400">
                      {selectedDetail.task.role_context} · Est.{" "}
                      {selectedDetail.task.estimated_effort}
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {selectedDetail.task.status === "Available" && (
                      <button
                        onClick={() =>
                          void handleTransition(selectedDetail.task.id, "Assigned")
                        }
                        disabled={busy}
                        className="inline-flex items-center gap-1.5 rounded bg-emerald-500 px-3 py-1.5 text-xs font-medium text-slate-950 hover:bg-emerald-400"
                      >
                        <Play className="h-3.5 w-3.5" /> Assign to Me
                      </button>
                    )}
                    {(selectedDetail.task.status === "Assigned" ||
                      selectedDetail.task.status === "Changes Requested") && (
                      <button
                        onClick={() =>
                          void handleTransition(selectedDetail.task.id, "In Progress")
                        }
                        disabled={busy}
                        className="inline-flex items-center gap-1.5 rounded bg-amber-500 px-3 py-1.5 text-xs font-medium text-slate-950 hover:bg-amber-400"
                      >
                        Start Work
                      </button>
                    )}
                    {ACTIVE_STATUSES.has(selectedDetail.task.status) && (
                      <button
                        onClick={() => void handleRequestHint(selectedDetail.task.id)}
                        disabled={busy}
                        className="inline-flex items-center gap-1.5 rounded border border-sky-500/40 bg-sky-500/10 px-3 py-1.5 text-xs font-medium text-sky-300 hover:bg-sky-500/20"
                      >
                        <Lightbulb className="h-3.5 w-3.5" />
                        Hint ({selectedDetail.task.hints_used_count})
                      </button>
                    )}
                  </div>
                </div>

                <div className="space-y-3 text-xs text-slate-300">
                  <div>
                    <h3 className="font-semibold text-slate-200">Engineering Scenario</h3>
                    <p className="mt-1 leading-relaxed">
                      {selectedDetail.task.engineering_scenario}
                    </p>
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <h3 className="font-semibold text-slate-200">Requirements</h3>
                      <ul className="mt-1 list-disc pl-4 space-y-0.5">
                        {selectedDetail.task.implementation_requirements.map((r, i) => (
                          <li key={i}>{r}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <h3 className="font-semibold text-slate-200">Acceptance Criteria</h3>
                      <ul className="mt-1 list-disc pl-4 space-y-0.5">
                        {selectedDetail.task.acceptance_criteria.map((c, i) => (
                          <li key={i}>{c}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                  {selectedDetail.task.relevant_files.length > 0 && (
                    <p className="text-slate-400">
                      <span className="font-semibold text-slate-300">Relevant files:</span>{" "}
                      <code>{selectedDetail.task.relevant_files.join(", ")}</code>
                    </p>
                  )}
                </div>

                {selectedDetail.hints.length > 0 && (
                  <div className="border-t border-slate-800 pt-3 space-y-2">
                    <h3 className="text-xs font-semibold text-sky-300">Progressive Hints</h3>
                    {selectedDetail.hints.map((h) => (
                      <div
                        key={h.id}
                        className="rounded border border-sky-500/20 bg-sky-950/20 p-2.5 text-xs text-slate-200"
                      >
                        {h.hint_text}
                      </div>
                    ))}
                  </div>
                )}

                {/* 10-Stage Guided Workflow Stepper */}
                <div className="border-t border-slate-800 pt-3">
                  <div className="flex flex-wrap gap-1">
                    {WORKFLOW_STAGES.map((st) => {
                      const isCurrent = selectedDetail.task.workflow_stage === st.id;
                      return (
                        <span
                          key={st.id}
                          className={`rounded px-2 py-0.5 text-[10px] font-medium ${
                            isCurrent
                              ? "bg-amber-500 text-slate-950"
                              : "bg-slate-800/80 text-slate-400"
                          }`}
                        >
                          {st.label}
                        </span>
                      );
                    })}
                  </div>
                </div>
              </div>

              {/* Guided Workflow Tabs */}
              <div className="flex flex-wrap gap-2">
                {(
                  [
                    ["plan", "1. Investigate & Plan"],
                    ["tests", "2. Testing"],
                    ["submit", "3. Submit & Review"],
                    ["teachback", "4. Teach-back & Assess"],
                  ] as const
                ).map(([id, label]) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setWorkflowTab(id)}
                    className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                      workflowTab === id
                        ? "bg-slate-800 text-amber-300 border border-amber-500/40"
                        : "border border-slate-800 bg-slate-900/40 text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {workflowTab === "plan" && (
                <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 space-y-4">
                  <div className="space-y-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                      Investigation Notes
                    </h3>
                    <textarea
                      rows={2}
                      value={invNotes}
                      onChange={(e) => setInvNotes(e.target.value)}
                      placeholder="Record files inspected, function behavior, and observations..."
                      className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                    />
                    <button
                      type="button"
                      disabled={busy || invNotes.trim().length < 5}
                      onClick={async () => {
                        setBusy(true);
                        try {
                          await forgeApi.saveInvestigation(selectedDetail.task.id, invNotes);
                          await selectTask(selectedDetail.task.id);
                        } finally {
                          setBusy(false);
                        }
                      }}
                      className="rounded border border-slate-700 bg-slate-800 px-3 py-1 text-xs text-slate-200 hover:bg-slate-700 disabled:opacity-50"
                    >
                      Save Investigation Notes
                    </button>
                  </div>

                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      setBusy(true);
                      setError(null);
                      try {
                        await forgeApi.submitPlan(selectedDetail.task.id, {
                          investigation_notes: invNotes,
                          problem_understanding: planUnderstanding,
                          likely_cause: planCause,
                          files_to_modify: planFiles
                            .split(",")
                            .map((s) => s.trim())
                            .filter(Boolean),
                          proposed_solution: planSolution,
                          potential_risks: planRisks,
                          testing_plan: planTesting,
                        });
                        await loadBoard();
                        await selectTask(selectedDetail.task.id);
                      } catch (err) {
                        setError(err instanceof Error ? err.message : "Plan submission failed.");
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="space-y-2.5 border-t border-slate-800 pt-3"
                  >
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                      Implementation Plan (Mentor Reviewed)
                    </h3>
                    <input
                      required
                      value={planUnderstanding}
                      onChange={(e) => setPlanUnderstanding(e.target.value)}
                      placeholder="Your understanding of the problem..."
                      className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                    />
                    <div className="grid gap-2.5 sm:grid-cols-2">
                      <input
                        required
                        value={planCause}
                        onChange={(e) => setPlanCause(e.target.value)}
                        placeholder="Likely root cause..."
                        className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                      />
                      <input
                        value={planFiles}
                        onChange={(e) => setPlanFiles(e.target.value)}
                        placeholder="Files to modify (comma-separated)..."
                        className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-xs text-slate-100"
                      />
                    </div>
                    <textarea
                      required
                      rows={2}
                      value={planSolution}
                      onChange={(e) => setPlanSolution(e.target.value)}
                      placeholder="Proposed solution and trade-offs..."
                      className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                    />
                    <div className="grid gap-2.5 sm:grid-cols-2">
                      <input
                        value={planRisks}
                        onChange={(e) => setPlanRisks(e.target.value)}
                        placeholder="Potential risks or regressions..."
                        className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                      />
                      <input
                        required
                        value={planTesting}
                        onChange={(e) => setPlanTesting(e.target.value)}
                        placeholder="How you will test it..."
                        className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={busy}
                      className="rounded bg-amber-500 px-3.5 py-1.5 text-xs font-medium text-slate-950 hover:bg-amber-400 disabled:opacity-50"
                    >
                      Submit Plan for Mentor Review
                    </button>
                  </form>

                  {selectedDetail.plans.length > 0 && (
                    <div className="space-y-2 border-t border-slate-800 pt-3 text-xs">
                      {selectedDetail.plans.map((pl) => (
                        <div
                          key={pl.id}
                          className="rounded border border-slate-800 bg-slate-950/60 p-3"
                        >
                          <span
                            className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${
                              pl.mentor_approved
                                ? "bg-emerald-500/20 text-emerald-300"
                                : "bg-amber-500/20 text-amber-300"
                            }`}
                          >
                            {pl.mentor_approved ? "PLAN APPROVED" : "NEEDS REFINEMENT"}
                          </span>
                          <p className="mt-1.5 text-slate-200">{pl.mentor_feedback}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {workflowTab === "tests" && (
                <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 space-y-3">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                    Record Test Verification
                  </h3>
                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      setBusy(true);
                      try {
                        await forgeApi.recordTestRun(selectedDetail.task.id, {
                          test_scope: testScope,
                          passed: testPassed,
                          output_summary: testOutput,
                          learner_explanation: testExplanation,
                        });
                        setTestScope("");
                        setTestOutput("");
                        setTestExplanation("");
                        await selectTask(selectedDetail.task.id);
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="space-y-2.5"
                  >
                    <div className="grid gap-2.5 sm:grid-cols-2">
                      <input
                        required
                        value={testScope}
                        onChange={(e) => setTestScope(e.target.value)}
                        placeholder="Test scope (e.g. pytest tests/test_preprocess.py)"
                        className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-xs text-slate-100"
                      />
                      <select
                        value={testPassed ? "pass" : "fail"}
                        onChange={(e) => setTestPassed(e.target.value === "pass")}
                        className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200"
                      >
                        <option value="pass">Passed</option>
                        <option value="fail">Failed</option>
                      </select>
                    </div>
                    <textarea
                      required
                      rows={2}
                      value={testOutput}
                      onChange={(e) => setTestOutput(e.target.value)}
                      placeholder="Paste observed test output..."
                      className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-xs text-slate-100"
                    />
                    <input
                      required
                      value={testExplanation}
                      onChange={(e) => setTestExplanation(e.target.value)}
                      placeholder="Explain why these tests pass or fail..."
                      className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                    />
                    <button
                      type="submit"
                      disabled={busy}
                      className="rounded bg-amber-500 px-3.5 py-1.5 text-xs font-medium text-slate-950 hover:bg-amber-400"
                    >
                      Save Test Result
                    </button>
                  </form>
                  {selectedDetail.test_runs.map((tr) => (
                    <div
                      key={tr.id}
                      className="rounded border border-slate-800 bg-slate-950/60 p-2.5 text-xs"
                    >
                      <span className={tr.passed ? "text-emerald-300" : "text-rose-300"}>
                        {tr.passed ? "PASS" : "FAIL"} · {tr.test_scope}
                      </span>
                      <p className="mt-1 text-slate-300">{tr.learner_explanation}</p>
                    </div>
                  ))}
                </div>
              )}

              {workflowTab === "teachback" && (
                <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                      Teach-Back &amp; Final Assessment
                    </h3>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={async () => {
                        setBusy(true);
                        try {
                          const tb = await forgeApi.generateTeachBack(selectedDetail.task.id);
                          setTbAnswers(tb.questions.map(() => ""));
                          await selectTask(selectedDetail.task.id);
                        } finally {
                          setBusy(false);
                        }
                      }}
                      className="rounded border border-sky-500/40 bg-sky-500/10 px-3 py-1 text-xs text-sky-300 hover:bg-sky-500/20"
                    >
                      Generate Teach-Back Questions
                    </button>
                  </div>

                  {selectedDetail.teach_backs.length > 0 && (
                    <div className="space-y-3 text-xs">
                      {selectedDetail.teach_backs[0].questions.map((q, idx) => (
                        <div key={idx} className="space-y-1">
                          <p className="font-medium text-slate-200">
                            Q{idx + 1}: {q}
                          </p>
                          <textarea
                            rows={2}
                            value={tbAnswers[idx] ?? ""}
                            onChange={(e) => {
                              const next = [...tbAnswers];
                              next[idx] = e.target.value;
                              setTbAnswers(next);
                            }}
                            placeholder="Explain your reasoning..."
                            className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                          />
                        </div>
                      ))}
                      <button
                        type="button"
                        disabled={busy || tbAnswers.length === 0}
                        onClick={async () => {
                          setBusy(true);
                          try {
                            await forgeApi.evaluateTeachBack(selectedDetail.task.id, tbAnswers);
                            await loadBoard();
                            await selectTask(selectedDetail.task.id);
                          } finally {
                            setBusy(false);
                          }
                        }}
                        className="rounded bg-amber-500 px-3.5 py-1.5 text-xs font-medium text-slate-950 hover:bg-amber-400"
                      >
                        Evaluate Teach-Back
                      </button>

                      {selectedDetail.teach_backs[0].mentor_feedback && (
                        <div className="rounded border border-slate-800 bg-slate-950/60 p-3">
                          <p className="font-mono text-amber-300">
                            {selectedDetail.teach_backs[0].passed ? "PASSED" : "NEEDS DEPTH"} ·
                            Concept {selectedDetail.teach_backs[0].conceptual_score}% ·
                            Accuracy {selectedDetail.teach_backs[0].accuracy_score}% ·
                            Reasoning {selectedDetail.teach_backs[0].reasoning_score}%
                          </p>
                          <p className="mt-1 text-slate-300">
                            {selectedDetail.teach_backs[0].mentor_feedback}
                          </p>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

              {/* Submission Form (shown on submit tab) */}
              {workflowTab === "submit" && ACTIVE_STATUSES.has(selectedDetail.task.status) && (
                <form
                  onSubmit={handleSubmit}
                  className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 space-y-3"
                >
                  <div className="flex items-center gap-2">
                    <ClipboardCheck className="h-4 w-4 text-amber-400" />
                    <h3 className="text-sm font-semibold text-slate-200">
                      Submit for Senior Mentor Review
                    </h3>
                  </div>
                  <input
                    required
                    value={subSummary}
                    onChange={(e) => setSubSummary(e.target.value)}
                    placeholder="Brief summary of what you investigated and changed..."
                    className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                  />
                  <textarea
                    rows={3}
                    value={subCode}
                    onChange={(e) => setSubCode(e.target.value)}
                    placeholder="Paste relevant code snippet or git diff..."
                    className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-xs text-slate-100"
                  />
                  <div className="grid gap-3 sm:grid-cols-2">
                    <select
                      value={subEvidenceType}
                      onChange={(e) => setSubEvidenceType(e.target.value)}
                      className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200"
                    >
                      <option value="test_execution">Test Execution Output</option>
                      <option value="runtime_verification">Runtime Verification</option>
                      <option value="code_inspection">Code Inspection</option>
                      <option value="learner_explanation">Learner Explanation</option>
                    </select>
                    <input
                      value={subOutput}
                      onChange={(e) => setSubOutput(e.target.value)}
                      placeholder="Paste observed test/runtime output..."
                      className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-xs text-slate-100"
                    />
                  </div>
                  <textarea
                    rows={2}
                    value={subExplanation}
                    onChange={(e) => setSubExplanation(e.target.value)}
                    placeholder="Explain why your fix works and what edge cases could still fail..."
                    className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
                  />
                  <button
                    type="submit"
                    disabled={busy || !subSummary.trim()}
                    className="inline-flex items-center gap-1.5 rounded bg-amber-500 px-3.5 py-1.5 text-xs font-medium text-slate-950 hover:bg-amber-400 disabled:opacity-50"
                  >
                    <Send className="h-3.5 w-3.5" /> Submit for Review
                  </button>
                </form>
              )}

              {/* Reviews */}
              {selectedDetail.reviews.length > 0 && (
                <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-slate-200">
                    Assessment &amp; Review History
                  </h3>
                  {selectedDetail.reviews.map((rev) => (
                    <div
                      key={rev.id}
                      className="rounded border border-slate-800 bg-slate-950/60 p-3.5 text-xs space-y-2"
                    >
                      <div className="flex items-center justify-between">
                        <span
                          className={`rounded px-2 py-0.5 font-mono uppercase ${
                            rev.overall_outcome === "approved"
                              ? "bg-emerald-500/20 text-emerald-300"
                              : "bg-amber-500/20 text-amber-300"
                          }`}
                        >
                          {rev.overall_outcome}
                        </span>
                        <span className="text-slate-500">
                          {new Date(rev.created_at).toLocaleString()}
                        </span>
                      </div>
                      {rev.problems_identified.length > 0 && (
                        <p className="text-rose-300">
                          Issues: {rev.problems_identified.join("; ")}
                        </p>
                      )}
                      {rev.understanding_questions.length > 0 && (
                        <p className="text-sky-300">
                          Follow-up question: {rev.understanding_questions.join(" ")}
                        </p>
                      )}
                      <p className="text-slate-300">
                        <span className="font-semibold">Next:</span> {rev.recommended_next_action}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
