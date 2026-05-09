import type { TraceEvent } from "../types";
import { eventColor } from "./traceColor";

export default function Timeline({ trace }: { trace: TraceEvent[] }) {
  return (
    <div>
      <div className="mb-1 flex items-center justify-between">
        <span className="text-[9.5px] uppercase tracking-wide text-slate-500">
          Timeline
        </span>
        <Legend />
      </div>
      <div className="flex h-5 gap-0.5 overflow-hidden rounded-md bg-slate-200 ring-1 ring-inset ring-slate-300 dark:bg-slate-900 dark:ring-slate-800">
        {trace.map((e) => (
          <div
            key={e.event_id}
            title={`step ${e.step_id} · ${e.kind}`}
            className={`flex-1 ${eventColor(e).bar}`}
          />
        ))}
      </div>
    </div>
  );
}

function Legend() {
  const items: Array<{ label: string; cls: string }> = [
    { label: "action", cls: "bg-slate-400 dark:bg-slate-500" },
    { label: "verify ok", cls: "bg-amber-400" },
    { label: "failed_visible", cls: "bg-orange-500" },
    { label: "failed_silent", cls: "bg-rose-500" },
    { label: "promotion", cls: "bg-violet-500" },
    { label: "budget", cls: "bg-slate-700 dark:bg-slate-200" },
  ];
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
      {items.map((i) => (
        <div
          key={i.label}
          className="flex items-center gap-1 text-[9.5px] text-slate-500 dark:text-slate-400"
        >
          <span className={`h-1.5 w-1.5 rounded-sm ${i.cls}`} />
          <span>{i.label}</span>
        </div>
      ))}
    </div>
  );
}
