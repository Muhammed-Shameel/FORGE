import { useState } from "react";
import { CheckCircle2, RefreshCw, XCircle } from "lucide-react";
import { forgeApi } from "../api/client";
import type { ConnectionTestResult, SafeSettings } from "../types/forge";

interface SettingsPageProps {
  settings: SafeSettings | null;
}

export function SettingsPage({ settings }: SettingsPageProps) {
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<ConnectionTestResult | null>(null);

  const handleTestConnection = async () => {
    setTesting(true);
    try {
      const result = await forgeApi.testConnection();
      setTestResult(result);
    } catch (err) {
      setTestResult({
        ok: false,
        model_name: settings?.gemini_model ?? "unknown",
        message: err instanceof Error ? err.message : "Connection test failed.",
        total_tokens: 0,
      });
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-100">
          Settings &amp; Configuration
        </h1>
        <p className="text-sm text-slate-400">
          API keys are stored exclusively in the local <code>.env</code> file on the backend and are never exposed to the browser.
        </p>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
          Gemini Integration
        </h2>

        <dl className="grid gap-4 sm:grid-cols-2 text-sm">
          <div className="rounded-md border border-slate-800 bg-slate-950/60 p-3">
            <dt className="text-xs text-slate-400">API Key Status</dt>
            <dd className="mt-1 font-medium">
              {settings?.gemini_configured ? (
                <span className="text-emerald-400">Configured (server-side .env)</span>
              ) : (
                <span className="text-rose-400">Not configured</span>
              )}
            </dd>
          </div>
          <div className="rounded-md border border-slate-800 bg-slate-950/60 p-3">
            <dt className="text-xs text-slate-400">Configured Model (GEMINI_MODEL)</dt>
            <dd className="mt-1 font-mono text-slate-100">
              {settings?.gemini_model ?? "—"}
            </dd>
          </div>
          <div className="rounded-md border border-slate-800 bg-slate-950/60 p-3">
            <dt className="text-xs text-slate-400">Request Timeout</dt>
            <dd className="mt-1 font-mono text-slate-100">
              {settings?.gemini_timeout_seconds ?? 30}s
            </dd>
          </div>
          <div className="rounded-md border border-slate-800 bg-slate-950/60 p-3">
            <dt className="text-xs text-slate-400">Context Window Budget / Prompt Version</dt>
            <dd className="mt-1 font-mono text-slate-100">
              {settings?.mentor_recent_history_limit ?? 8} turns · v{settings?.prompt_version ?? "1.0.0"}
            </dd>
          </div>
        </dl>

        <div className="pt-2">
          <button
            onClick={handleTestConnection}
            disabled={testing}
            className="inline-flex items-center gap-2 rounded-md border border-slate-700 bg-slate-800 px-3.5 py-2 text-sm font-medium text-slate-100 transition hover:bg-slate-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${testing ? "animate-spin" : ""}`} />
            {testing ? "Testing Gemini Connection..." : "Test Gemini Connection"}
          </button>

          {testResult && (
            <div
              className={`mt-3 flex items-start gap-2.5 rounded-md border p-3 text-xs ${
                testResult.ok
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                  : "border-rose-500/40 bg-rose-500/10 text-rose-200"
              }`}
            >
              {testResult.ok ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              ) : (
                <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              )}
              <div>
                <p className="font-semibold">{testResult.message}</p>
                {testResult.total_tokens > 0 && (
                  <p className="mt-0.5 opacity-80">Tokens used: {testResult.total_tokens}</p>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
