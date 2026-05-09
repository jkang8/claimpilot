import { Bot } from "lucide-react";
import type { RunResult, TraceEvent } from "../types";
import LiveView from "./LiveView";
import Timeline from "./Timeline";
import TraceLog from "./TraceLog";
import RunResultCard from "./RunResultCard";

interface Props {
  result: RunResult;
  fixture: string;
  dryRun: boolean;
  runLoading: boolean;
  bootstrapLoading?: boolean;
  loadError?: string | null;
  onDryRunChange: (value: boolean) => void;
  onRun: () => void | Promise<void>;
}

export default function RunPanel({
  result,
  fixture,
  dryRun,
  runLoading,
  bootstrapLoading = false,
  loadError,
  onDryRunChange,
  onRun,
}: Props) {
  const agentActing = runLoading && !dryRun && !bootstrapLoading;

  return (
    <section className="flex min-h-0 flex-col bg-white/10 dark:bg-slate-950/10">
      <div className="flex items-center justify-between border-b border-[var(--glass-1-border)] px-4 py-2.5">
        <div className="flex items-baseline gap-2">
          <h2 className="text-[13px] font-semibold">Run</h2>
          <span className="font-mono text-[10px] text-slate-500">
            {result.run_id}
          </span>
        </div>
        <div className="flex flex-wrap items-center justify-end gap-2 text-[10px] text-slate-500 dark:text-slate-400">
          {agentActing && (
            <span className="cp-gradient flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[10px] font-medium text-white shadow-sm">
              <span className="relative flex h-1.5 w-1.5">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-white opacity-75" />
                <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-white" />
              </span>
              <Bot size={11} />
              agent acting
            </span>
          )}
          <span className="hidden font-mono sm:inline">
            fixture {fixture} · steps {result.step_count} ·{" "}
            <span className="text-slate-700 dark:text-slate-300">
              {counts(result.trace)}
            </span>
          </span>
          <label className="flex cursor-pointer items-center gap-1.5 rounded-md border border-[var(--glass-2-border)] bg-white/40 px-1.5 py-0.5 backdrop-blur-sm dark:bg-slate-800/30">
            <input
              type="checkbox"
              checked={dryRun}
              onChange={(e) => onDryRunChange(e.target.checked)}
              className="rounded border-slate-300 accent-[var(--cp-accent)] dark:border-slate-600"
            />
            <span>dry run</span>
          </label>
          <button
            type="button"
            onClick={() => void onRun()}
            disabled={runLoading}
            title={bootstrapLoading ? "Waiting for initial API sync…" : undefined}
            className="rounded-md border border-indigo-400/40 bg-indigo-600 px-2.5 py-0.5 font-medium text-white hover:bg-indigo-500 disabled:opacity-60 dark:border-indigo-500/30 dark:bg-indigo-600/90 dark:hover:bg-indigo-500/90"
          >
            {runLoading ? (
              <span>{dryRun ? "Refreshing…" : "Running Lightcone… (can take minutes)"}</span>
            ) : dryRun ? (
              "Refresh run"
            ) : (
              "Run browser"
            )}
          </button>
          <a
            href={result.session.replay_url}
            target="_blank"
            rel="noreferrer"
            className="rounded-md border border-[var(--glass-2-border)] bg-white/30 px-1.5 py-0.5 backdrop-blur-sm hover:bg-white/50 hover:text-slate-900 dark:bg-slate-800/20 dark:hover:bg-slate-700/40 dark:hover:text-slate-200"
          >
            replay
          </a>
        </div>
      </div>

      {loadError ? (
        <div className="border-b border-rose-400/40 bg-rose-500/10 px-4 py-2 text-[11px] text-rose-800 dark:bg-rose-500/15 dark:text-rose-100">
          {loadError}.{" "}
          <span className="opacity-80">
            For the UI proxy, run{" "}
            <code className="rounded bg-rose-200/70 px-0.5 font-mono text-[10px] dark:bg-rose-900/70">
              uv run claimpilot-api
            </code>{" "}
            and ensure{" "}
            <code className="rounded bg-rose-200/70 px-0.5 font-mono text-[10px] dark:bg-rose-900/70">
              TZAFON_API_KEY
            </code>
            {" "}
            (or set{" "}
            <code className="rounded bg-rose-200/70 px-0.5 font-mono text-[10px] dark:bg-rose-900/70">
              CLAIMPILOT_SIMULATE_BROWSER=true
            </code>
            {" "}
            in <code className="font-mono text-[10px]">.env</code> for an offline iframe demo).
          </span>
        </div>
      ) : null}

      {agentActing ? (
        <div className="border-b border-[var(--cp-accent)]/25 bg-[var(--cp-accent)]/8 px-4 py-2 text-[11px] text-slate-800 dark:text-slate-100">
          Live run in progress — the{" "}
          <span className="font-medium">trace timeline updates as each browser step completes</span>{" "}
          (runs often{" "}
          <span className="font-medium">1–10+ minutes</span>
          ). There are no rows during long <span className="font-mono text-[10px]">responses.create</span>{" "}
          waits; watch the{" "}
          <code className="font-mono text-[10px]">claimpilot-api</code> logs for{" "}
          <span className="font-mono text-[10px]">Northstar:</span> /{" "}
          <span className="font-mono text-[10px]">screenshot:</span> between steps. Keep this tab open.
        </div>
      ) : null}

      {/* Right column: live view (auto), trace (1fr), result (20%) */}
      <div className="grid min-h-0 flex-1 grid-rows-[auto_minmax(0,1fr)_20%]">
        <div className="border-b border-[var(--glass-1-border)] px-4 pb-3 pt-2.5">
          <LiveView session={result.session} />
        </div>

        <div className="flex min-h-0 flex-col">
          <div className="px-4 pb-1.5 pt-2.5">
            <Timeline trace={result.trace} stoppedBecause={result.stopped_because} />
          </div>
          <TraceLog trace={result.trace} />
        </div>

        <div className="min-h-0 overflow-y-auto border-t border-[var(--glass-1-border)] p-3">
          <RunResultCard result={result} />
        </div>
      </div>
    </section>
  );
}

function counts(trace: TraceEvent[]) {
  const c = { action: 0, verify: 0, promote: 0 };
  for (const e of trace) {
    if (e.kind === "action") c.action++;
    else if (e.kind === "verification") c.verify++;
    else if (e.kind === "promotion") c.promote++;
  }
  return `${c.action} actions · ${c.verify} verifies · ${c.promote} promotion${c.promote === 1 ? "" : "s"}`;
}
