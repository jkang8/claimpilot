import type { RunResult, StoppedReason } from "../types";

const STOP_LABEL: Record<StoppedReason, string> = {
  review_screen_reached: "Stopped at review screen",
  constraint_block: "Stopped by hard constraint",
  budget_exhausted: "Stopped — budget exhausted",
  needs_user_input: "Paused — needs your input",
  user_canceled: "Canceled by user",
  error: "Stopped — error",
  dry_run_preview: "Dry run — browser not started",
  simulated_browser: "Simulated browser (offline demo)",
  streaming_live: "Streaming — automation in progress",
};

const STOP_TONE: Record<StoppedReason, string> = {
  review_screen_reached: "emerald",
  constraint_block: "amber",
  budget_exhausted: "rose",
  needs_user_input: "amber",
  user_canceled: "slate",
  error: "rose",
  dry_run_preview: "slate",
  simulated_browser: "indigo",
  streaming_live: "sky",
};

export default function RunResultCard({ result }: { result: RunResult }) {
  const tone = STOP_TONE[result.stopped_because];
  return (
    <div
      className={`overflow-hidden rounded-lg border ${toneBorder(tone)} ${toneBg(tone)}`}
    >
      <div className="flex flex-col gap-2 px-3 py-2 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            <span
              className={`rounded px-1.5 py-0.5 text-[9.5px] font-semibold uppercase tracking-wide ${tonePill(tone)}`}
            >
              RunResult
            </span>
            <span className="font-mono text-[10px] text-slate-500">
              {result.run_id}
            </span>
            <span className="text-[10px] text-slate-500">
              · {result.step_count} steps
            </span>
          </div>
          <div className={`mt-1 text-[12.5px] font-medium ${toneText(tone)}`}>
            {STOP_LABEL[result.stopped_because]}
          </div>
          <div className="mt-0.5 text-[11px] leading-snug text-slate-600 dark:text-slate-300">
            {result.stopped_detail}
          </div>
        </div>
        <div className="flex shrink-0 gap-2">
          <button className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-200 dark:hover:bg-slate-700">
            Edit answers
          </button>
          <button
            disabled
            title="Submit is intentionally disabled — human review required"
            className="cursor-not-allowed rounded-md bg-emerald-500/50 px-2.5 py-1 text-[11px] font-medium text-white"
          >
            Submit (disabled)
          </button>
        </div>
      </div>

      {result.questions_for_user.length > 0 && (
        <div className="border-t border-slate-200 bg-white/60 px-3 py-2 dark:border-slate-800 dark:bg-slate-900/40">
          <div className="flex items-center justify-between">
            <span className="text-[9.5px] uppercase tracking-wide text-slate-500">
              Questions for you · {result.questions_for_user.length}
            </span>
            <span className="text-[9.5px] text-slate-500">
              {result.fields_touched.length} fields touched
            </span>
          </div>
          <ul className="mt-1.5 grid gap-1.5 sm:grid-cols-2">
            {result.questions_for_user.map((q) => (
              <li
                key={q}
                className="rounded-md bg-amber-400/15 px-2 py-1.5 text-[11px] leading-snug text-amber-900 ring-1 ring-inset ring-amber-400/30 dark:bg-amber-400/10 dark:text-amber-100 dark:ring-amber-400/20"
              >
                {q}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function toneBorder(t: string) {
  if (t === "emerald") return "border-emerald-500/40";
  if (t === "amber") return "border-amber-500/40";
  if (t === "rose") return "border-rose-500/40";
  if (t === "indigo") return "border-indigo-500/40";
  if (t === "sky") return "border-sky-500/45";
  return "border-slate-300 dark:border-slate-700";
}
function toneBg(t: string) {
  if (t === "emerald") return "bg-emerald-500/5";
  if (t === "amber") return "bg-amber-500/5";
  if (t === "rose") return "bg-rose-500/5";
  if (t === "indigo") return "bg-indigo-500/5";
  if (t === "sky") return "bg-sky-500/10";
  return "bg-white dark:bg-slate-900/40";
}
function toneText(t: string) {
  if (t === "emerald") return "text-emerald-800 dark:text-emerald-200";
  if (t === "amber") return "text-amber-800 dark:text-amber-200";
  if (t === "rose") return "text-rose-800 dark:text-rose-200";
  if (t === "indigo") return "text-indigo-900 dark:text-indigo-100";
  if (t === "sky") return "text-sky-950 dark:text-sky-100";
  return "text-slate-900 dark:text-slate-100";
}
function tonePill(t: string) {
  if (t === "emerald")
    return "bg-emerald-400/20 text-emerald-800 dark:text-emerald-200";
  if (t === "amber")
    return "bg-amber-400/20 text-amber-800 dark:text-amber-200";
  if (t === "rose") return "bg-rose-400/20 text-rose-800 dark:text-rose-200";
  if (t === "indigo")
    return "bg-indigo-400/25 text-indigo-900 dark:text-indigo-100";
  if (t === "sky") return "bg-sky-400/25 text-sky-950 dark:text-sky-50";
  return "bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-200";
}
