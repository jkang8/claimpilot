import type { TraceEvent } from "../types";
import { eventColor } from "./traceColor";

export default function TraceLog({ trace }: { trace: TraceEvent[] }) {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex items-center justify-between border-y border-[var(--glass-1-border)] bg-white/40 px-4 py-1.5 backdrop-blur-sm dark:bg-slate-900/30">
        <span className="text-[9.5px] uppercase tracking-wide text-slate-500">
          Typed trace · {trace.length} events
        </span>
        <span className="font-mono text-[9.5px] text-slate-500">
          append-only
        </span>
      </div>
      <ol className="flex min-h-0 flex-1 flex-col gap-1.5 overflow-y-auto px-4 py-2.5">
        {trace.length === 0 ? (
          <li className="list-none py-8 text-center text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">
            No trace events yet. This list updates from the ClaimPilot API when you{" "}
            <span className="font-medium text-slate-600 dark:text-slate-300">Refresh run</span>{" "}
            (dry run) or complete a live browser run.
          </li>
        ) : (
          trace.map((e) => <EventRow key={e.event_id} event={e} />)
        )}
      </ol>
    </div>
  );
}

function EventRow({ event }: { event: TraceEvent }) {
  const c = eventColor(event);
  return (
    <li
      className={`group rounded-lg border border-slate-200 bg-white ring-1 ring-inset dark:border-slate-800 dark:bg-slate-900/40 ${c.ring}`}
    >
      <div className="flex items-start gap-2.5 px-2.5 py-2">
        <div className="flex flex-col items-center pt-0.5">
          <span className={`h-2 w-2 rounded-full ${c.dot}`} />
          <span className="mt-0.5 font-mono text-[9.5px] text-slate-500">
            #{event.step_id}
          </span>
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <span
              className={`rounded px-1.5 py-0.5 text-[9.5px] font-semibold uppercase tracking-wide ${c.pill}`}
            >
              {c.label}
            </span>
            <span className="font-mono text-[9.5px] text-slate-500">
              {fmtTs(event.ts)}
            </span>
          </div>

          <div className="font-log mt-1 text-[11px] leading-relaxed text-slate-800 dark:text-slate-200">
            <EventBody event={event} />
          </div>
        </div>
      </div>
    </li>
  );
}

function EventBody({ event }: { event: TraceEvent }) {
  switch (event.kind) {
    case "action":
      return (
        <>
          <div className="text-slate-700 dark:text-slate-300">{event.goal}</div>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 font-mono text-[10.5px]">
            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-700 dark:bg-slate-800 dark:text-slate-300">
              {event.action}
            </span>
            <span className="truncate text-slate-500 dark:text-slate-400">
              {event.target_ref}
            </span>
            <span className="ml-auto text-slate-500">{event.duration_ms}ms</span>
          </div>
          {event.triggers_fired.length > 0 && (
            <div className="mt-1.5 flex flex-wrap gap-1">
              {event.triggers_fired.map((t) => (
                <span
                  key={t}
                  className="rounded bg-amber-400/15 px-1.5 py-0.5 text-[9.5px] text-amber-700 ring-1 ring-inset ring-amber-400/30 dark:bg-amber-400/10 dark:text-amber-300 dark:ring-amber-400/30"
                >
                  trigger · {t}
                </span>
              ))}
            </div>
          )}
        </>
      );
    case "verification":
      return (
        <>
          <div className="text-[10.5px] text-slate-500 dark:text-slate-400">
            triggered by{" "}
            <span className="font-mono text-slate-700 dark:text-slate-300">
              {event.trigger}
            </span>
            <span className="mx-1.5 text-slate-400 dark:text-slate-600">·</span>
            <span className="font-mono">{event.latency_ms}ms</span>
          </div>
          <div className="mt-0.5 italic text-slate-700 dark:text-slate-300">
            "{event.evidence}"
          </div>
          {event.verdict !== "SUCCESS" && (
            <div className="mt-1.5 flex gap-2">
              <ScreenThumb label="before" url={event.before_screenshot_url} />
              <ScreenThumb label="after" url={event.after_screenshot_url} />
            </div>
          )}
        </>
      );
    case "promotion":
      return (
        <>
          <div className="text-slate-700 dark:text-slate-300">
            {event.reason}
          </div>
          <div className="mt-1.5 grid grid-cols-2 gap-1.5 rounded-md bg-violet-500/10 p-1.5 text-[10.5px] ring-1 ring-inset ring-violet-500/20 dark:bg-violet-500/5">
            <div>
              <div className="text-[9.5px] uppercase tracking-wide text-violet-700/80 dark:text-violet-300/70">
                ground coords
              </div>
              <div className="font-mono text-slate-800 dark:text-slate-200">
                ({event.ground_coordinates.x.toFixed(2)},{" "}
                {event.ground_coordinates.y.toFixed(2)})
              </div>
            </div>
            <div>
              <div className="text-[9.5px] uppercase tracking-wide text-violet-700/80 dark:text-violet-300/70">
                executed via
              </div>
              <div className="font-mono text-slate-800 dark:text-slate-200">
                {event.executed_via}
              </div>
            </div>
            <div className="col-span-2 text-slate-700 dark:text-slate-300">
              {event.ground_reasoning}
            </div>
          </div>
        </>
      );
    case "budget":
      return (
        <div className="font-mono text-[10.5px] text-slate-700 dark:text-slate-300">
          {event.counter_name}
          <span className="mx-1.5 text-slate-400 dark:text-slate-600">→</span>
          {event.value}
          {event.exhausted && (
            <span className="ml-2 rounded bg-rose-500/15 px-1.5 py-0.5 text-rose-700 dark:text-rose-300">
              exhausted
            </span>
          )}
        </div>
      );
  }
}

function ScreenThumb({ label, url }: { label: string; url: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-[9.5px] uppercase tracking-wide text-slate-500">
        {label}
      </span>
      <div className="flex h-12 w-20 items-center justify-center rounded border border-slate-200 bg-slate-100 font-mono text-[9px] text-slate-500 dark:border-slate-700 dark:bg-slate-800/60">
        {url.split("/").pop()}
      </div>
    </div>
  );
}

function fmtTs(iso: string) {
  const d = new Date(iso);
  return d.toLocaleTimeString("en-US", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}
