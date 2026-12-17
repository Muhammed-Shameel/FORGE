import { useEffect, useState } from "react";
import Editor from "@monaco-editor/react";
import { FileCode2, Lock, Save, Sparkles } from "lucide-react";
import type { FileContent } from "../types/forge";

interface CodeEditorPanelProps {
  file: FileContent;
  saving: boolean;
  onSave: (relPath: string, content: string) => Promise<void>;
  onReviewFile: (relPath: string) => void;
}

function toMonacoLanguage(lang: string): string {
  switch (lang) {
    case "python":
      return "python";
    case "json":
      return "json";
    case "markdown":
      return "markdown";
    case "yaml":
      return "yaml";
    case "javascript":
      return "javascript";
    case "typescript":
      return "typescript";
    case "html":
      return "html";
    case "css":
      return "css";
    case "sql":
      return "sql";
    default:
      return "plaintext";
  }
}

export function CodeEditorPanel({
  file,
  saving,
  onSave,
  onReviewFile,
}: CodeEditorPanelProps) {
  const [draft, setDraft] = useState(file.content);

  useEffect(() => {
    setDraft(file.content);
  }, [file.rel_path, file.sha256_hash, file.content]);

  const isReadOnly =
    file.truncated ||
    file.language === "notebook" ||
    file.rel_path === ".forge_project.json";

  const isDirty = !isReadOnly && draft !== file.content;

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        if (!isReadOnly && isDirty) {
          e.preventDefault();
          void onSave(file.rel_path, draft);
        }
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [draft, file.rel_path, isDirty, isReadOnly, onSave]);

  return (
    <div className="flex h-full flex-col">
      {/* File Header Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-900/80 px-3 py-2">
        <div className="flex min-w-0 items-center gap-2">
          <FileCode2 className="h-4 w-4 shrink-0 text-amber-400" />
          <span className="truncate font-mono text-xs font-medium text-slate-100">
            {file.rel_path}
          </span>
          {isDirty && (
            <span
              title="Unsaved changes"
              className="inline-flex items-center gap-1 rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-medium text-amber-300"
            >
              ● Unsaved
            </span>
          )}
          {isReadOnly && (
            <span className="inline-flex items-center gap-1 rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-400">
              <Lock className="h-2.5 w-2.5" />
              Read-only
            </span>
          )}
          <span className="hidden rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-slate-400 sm:inline">
            {file.language} · {file.total_lines}L
          </span>
        </div>

        <div className="flex items-center gap-2">
          {!isReadOnly && (
            <button
              onClick={() => void onSave(file.rel_path, draft)}
              disabled={!isDirty || saving}
              className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs font-medium transition ${
                isDirty
                  ? "bg-amber-500 text-slate-950 hover:bg-amber-400"
                  : "border border-slate-700 bg-slate-800 text-slate-400 opacity-60"
              }`}
            >
              <Save className="h-3 w-3" />
              {saving ? "Saving..." : "Save"}
            </button>
          )}
          <button
            onClick={() => onReviewFile(file.rel_path)}
            className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200 transition hover:bg-slate-700"
          >
            <Sparkles className="h-3 w-3 text-amber-400" />
            Review File
          </button>
        </div>
      </div>

      {/* Editor Body */}
      <div className="min-h-0 flex-1 bg-slate-950">
        {file.language === "notebook" && file.notebook_cells.length > 0 ? (
          <div className="h-full overflow-y-auto p-4 space-y-3">
            {file.notebook_cells.map((cell, i) => (
              <div key={i} className="rounded border border-slate-800 bg-slate-900/60 p-3">
                <div className="mb-1.5 font-mono text-[10px] uppercase text-slate-500">
                  [{cell.cell_type}]
                </div>
                <pre className="overflow-x-auto font-mono text-xs text-slate-200 whitespace-pre-wrap">
                  {cell.source}
                </pre>
              </div>
            ))}
          </div>
        ) : (
          <Editor
            height="100%"
            language={toMonacoLanguage(file.language)}
            theme="vs-dark"
            value={draft}
            onChange={(val) => setDraft(val ?? "")}
            options={{
              readOnly: isReadOnly,
              minimap: { enabled: false },
              fontSize: 13,
              lineNumbers: "on",
              scrollBeyondLastLine: false,
              automaticLayout: true,
              tabSize: 4,
              wordWrap: "on",
              padding: { top: 10 },
            }}
          />
        )}
      </div>
    </div>
  );
}
