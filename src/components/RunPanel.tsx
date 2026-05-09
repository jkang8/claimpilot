import type { RunResult, TraceEvent } from "../types";
import LiveView from "./LiveView";
import Timeline from "./Timeline";
import TraceLog from "./TraceLog";
import RunResultCard from "./RunResultCard";

interface Props {
  result: RunResult;
}

export default function RunPanel({ result }: Props) {
  return (
    <section className="flex min-h-0 flex-col bg-slate-50 dark:bg-slate-950">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2.5 dark:border-slate-800">
        <div className="flex items-baseline gap-2">
          <h2 className="text-[13px] font-semibold">Run</h2>
          <span className="font-mono text-[10px] text-slate-500">
            {result.run_id}
          </span>
        </div>
        <div className="flex items-center gap-2 text-[10px] text-slate-500 dark:text-slate-400">
          <span className="hidden font-mono sm:inline">
            steps {result.step_count} ·{" "}
            <span className="text-slate-700 dark:text-slate-300">
              {counts(result.trace)}
            </span>
          </span>
          <a
            href={result.session.replay_url}
            className="rounded-md border border-slate-200 px-1.5 py-0.5 hover:border-slate-400 hover:text-slate-900 dark:border-slate-700 dark:hover:border-slate-500 dark:hover:text-slate-200"
          >
            replay
          </a>
        </div>
      </div>

      {/* Right column: live view (auto), trace (1fr), result (20%) */}
      <div className="grid min-h-0 flex-1 grid-rows-[auto_minmax(0,1fr)_20%]">
        <div className="border-b border-slate-200 px-4 pb-3 pt-2.5 dark:border-slate-800">
          <LiveView session={result.session} />
        </div>

        <div className="flex min-h-0 flex-col">
          <div className="px-4 pb-1.5 pt-2.5">
            <Timeline trace={result.trace} />
          </div>
          <TraceLog trace={result.trace} />
        </div>

        <div className="min-h-0 overflow-y-auto border-t border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900/40">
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
