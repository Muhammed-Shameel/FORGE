import { useEffect, useState } from "react";
import { Brain, Edit3, History, Layers } from "lucide-react";
import { forgeApi } from "../api/client";
import type {
  ActiveTask,
  ContextDebugInfo,
  EpisodicMemory,
  LearningSession,
  SemanticMemory,
} from "../types/forge";

export function EngineeringJournalPage() {
  const [sessions, setSessions] = useState<LearningSession[]>([]);
  const [episodic, setEpisodic] = useState<EpisodicMemory[]>([]);
  const [semantic, setSemantic] = useState<SemanticMemory[]>([]);
  const [activeTask, setActiveTask] = useState<ActiveTask | null>(null);
  const [contextPreview, setContextPreview] = useState<ContextDebugInfo | null>(null);
  const [editingEventId, setEditingEventId] = useState<number | null>(null);
  const [editText, setEditText] = useState("");
  const [editingSemId, setEditingSemId] = useState<number | null>(null);
  const [editSemText, setEditSemText] = useState("");

  const loadAll = async () => {
    const [sess, ep, sem, task, ctx] = await Promise.all([
      forgeApi.getSessions(),
      forgeApi.getEpisodicMemories(50),
      forgeApi.getSemanticMemories(),
      forgeApi.getActiveTask(),
      forgeApi.getContextPreview(),
    ]);
    setSessions(sess);
    setEpisodic(ep);
    setSemantic(sem);
    setActiveTask(task);
    setContextPreview(ctx);
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const handleSaveEvent = async (id: number) => {
    if (!editText.trim()) return;
    await forgeApi.correctEpisodicMemory(id, { description: editText.trim() });
    setEditingEventId(null);
    await loadAll();
  };

  const handleSaveSemantic = async (id: number) => {
    if (!editSemText.trim()) return;
    await forgeApi.correctSemanticMemory(id, editSemText.trim());
    setEditingSemId(null);
    await loadAll();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-100">
          Engineering Journal &amp; Memory Inspection
        </h1>
        <p className="text-sm text-slate-400">
          Inspect session summaries, active task state, consolidated observations, and correct any inaccurate AI memory.
        </p>
      </div>

      {/* Active Task + Context Transparency */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-amber-400" />
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
              Active Task Memory
            </h2>
          </div>
          {!activeTask ? (
            <p className="mt-3 text-xs text-slate-400">No active assignment recorded yet.</p>
          ) : (
            <div className="mt-3 space-y-2 text-xs text-slate-300">
              <p className="text-sm font-semibold text-slate-100">{activeTask.title}</p>
              <p className="text-slate-400">
                Domain: {activeTask.domain} · Stage: {activeTask.stage}
              </p>
              {activeTask.next_expected_action && (
                <p className="rounded bg-slate-950 p-2 text-amber-200">
                  Next: {activeTask.next_expected_action}
                </p>
              )}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5">
          <div className="flex items-center gap-2">
            <Brain className="h-4 w-4 text-sky-400" />
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
              Context Transparency (Next Turn)
            </h2>
          </div>
          {contextPreview && (
            <div className="mt-3 space-y-1.5 text-xs text-slate-300">
              <p>
                Active domain: <span className="font-mono text-amber-300">{contextPreview.active_domain}</span> ·
                Est. tokens: <span className="font-mono">{contextPreview.estimated_tokens}</span>
              </p>
              <p className="text-slate-400">
                Included: {contextPreview.included_categories.join(", ") || "none"}
              </p>
              <p className="text-slate-400">
                Excluded: {contextPreview.historical_messages_excluded} older msgs,{" "}
                {contextPreview.episodic_memories_excluded} unrelated events
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Session History */}
      <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-emerald-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Session History
          </h2>
        </div>
        {sessions.length === 0 ? (
          <p className="mt-3 text-xs text-slate-400">No sessions recorded yet.</p>
        ) : (
          <div className="mt-3 space-y-2.5">
            {sessions.map((s) => (
              <div
                key={s.id}
                className="rounded border border-slate-800 bg-slate-950/60 p-3 text-xs"
              >
                <div className="flex items-center justify-between text-slate-400">
                  <span className="font-mono font-semibold text-slate-200">
                    Session #{s.id} ({s.status})
                  </span>
                  <span>{new Date(s.started_at).toLocaleString()}</span>
                </div>
                {s.summary && <p className="mt-1.5 text-slate-300">{s.summary}</p>}
                {s.next_action && (
                  <p className="mt-1 text-amber-300/90">Next: {s.next_action}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Semantic & Episodic Memory */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Consolidated Observations (Semantic)
          </h2>
          {semantic.length === 0 ? (
            <p className="mt-3 text-xs text-slate-400">No consolidated observations yet.</p>
          ) : (
            <ul className="mt-3 space-y-2.5">
              {semantic.map((sm) => (
                <li
                  key={sm.id}
                  className="rounded border border-slate-800 bg-slate-950/60 p-3 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-amber-300">{sm.domain}</span>
                    <button
                      onClick={() => {
                        setEditingSemId(sm.id);
                        setEditSemText(sm.statement);
                      }}
                      className="text-slate-400 hover:text-slate-200"
                      title="Correct observation"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  {editingSemId === sm.id ? (
                    <div className="mt-2 flex gap-2">
                      <input
                        value={editSemText}
                        onChange={(e) => setEditSemText(e.target.value)}
                        className="flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-slate-100"
                      />
                      <button
                        onClick={() => void handleSaveSemantic(sm.id)}
                        className="rounded bg-amber-500 px-2.5 py-1 text-xs font-medium text-slate-950"
                      >
                        Save
                      </button>
                    </div>
                  ) : (
                    <p className="mt-1 text-slate-300">{sm.statement}</p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Recorded Learning Events (Episodic)
          </h2>
          {episodic.length === 0 ? (
            <p className="mt-3 text-xs text-slate-400">No learning events recorded yet.</p>
          ) : (
            <ul className="mt-3 space-y-2.5">
              {episodic.map((ev) => (
                <li
                  key={ev.id}
                  className="rounded border border-slate-800 bg-slate-950/60 p-3 text-xs"
                >
                  <div className="flex items-center justify-between text-[11px] text-slate-400">
                    <span>
                      {ev.domain} · {ev.event_type} ({ev.outcome})
                      {ev.is_corrected && " · corrected"}
                    </span>
                    <button
                      onClick={() => {
                        setEditingEventId(ev.id);
                        setEditText(ev.description);
                      }}
                      className="text-slate-400 hover:text-slate-200"
                      title="Correct event"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  {editingEventId === ev.id ? (
                    <div className="mt-2 flex gap-2">
                      <input
                        value={editText}
                        onChange={(e) => setEditText(e.target.value)}
                        className="flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-slate-100"
                      />
                      <button
                        onClick={() => void handleSaveEvent(ev.id)}
                        className="rounded bg-amber-500 px-2.5 py-1 text-xs font-medium text-slate-950"
                      >
                        Save
                      </button>
                    </div>
                  ) : (
                    <p className="mt-1 text-slate-200">{ev.description}</p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
