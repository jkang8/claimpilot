import { AlertCircle, CheckCircle, Clock, ShieldCheck, XCircle } from "lucide-react";
import type { RunResult, StoppedReason } from "../types";

const STOP_LABEL: Record<StoppedReason, string> = {
  review_screen_reached: "Stopped at review screen",
  constraint_block: "Stopped by hard constraint",
  budget_exhausted: "Stopped — budget exhausted",
  needs_user_input: "Paused — needs your input",
  post_mfa_continue: "MFA complete — same browser session",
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
  post_mfa_continue: "sky",
  user_canceled: "slate",
  error: "rose",
  dry_run_preview: "slate",
  simulated_browser: "indigo",
  streaming_live: "sky",
};

function StopIcon({ reason, tone }: { reason: StoppedReason; tone: string }) {
  const cls = `shrink-0 ${
    tone === "emerald"
      ? "text-emerald-600 dark:text-emerald-400"
      : tone === "amber"
        ? "text-amber-600 dark:text-amber-400"
        : tone === "rose"
          ? "text-rose-600 dark:text-rose-400"
          : tone === "indigo"
            ? "text-indigo-600 dark:text-indigo-400"
            : tone === "sky"
              ? "text-sky-600 dark:text-sky-400"
              : "text-slate-500 dark:text-slate-400"
  }`;
  if (reason === "review_screen_reached") return <ShieldCheck size={16} className={cls} />;
  if (reason === "error" || reason === "budget_exhausted") return <XCircle size={16} className={cls} />;
  if (reason === "needs_user_input" || reason === "constraint_block" || reason === "post_mfa_continue")
    return <AlertCircle size={16} className={cls} />;
  if (reason === "user_canceled") return <Clock size={16} className={cls} />;
  return <CheckCircle size={16} className={cls} />;
}

export default function RunResultCard({ result }: { result: RunResult }) {
  const tone = STOP_TONE[result.stopped_because];
  return (
    <div className={`glass-2 glass-sheen overflow-hidden rounded-lg`}>
      <div className="relative z-[1] flex flex-col gap-2 px-3 py-2 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 overflow-hidden">
          <div className="flex items-center gap-1.5">
            <StopIcon reason={result.stopped_because} tone={tone} />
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
          <div className="font-log mt-0.5 line-clamp-4 text-[10.5px] leading-snug text-slate-600 dark:text-slate-300">
            {result.stopped_detail}
          </div>
        </div>
        <div className="flex shrink-0 gap-2">
          <button className="rounded-md border border-[var(--glass-2-border)] bg-white/60 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-white/80 dark:bg-slate-800/40 dark:text-slate-200 dark:hover:bg-slate-700/60">
            Edit answers
          </button>
          <button
            disabled
            title="Submit is intentionally disabled — human review required"
            className="cursor-not-allowed rounded-md bg-emerald-500/40 px-2.5 py-1 text-[11px] font-medium text-white"
          >
            Submit (disabled)
          </button>
        </div>
      </div>

      {result.questions_for_user.length > 0 && (
        <div className="relative z-[1] border-t border-[var(--glass-1-border)] bg-white/30 px-3 py-2 dark:bg-slate-900/20">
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
                className="font-log rounded-md bg-amber-400/15 px-2 py-1.5 text-[10.5px] leading-snug text-amber-900 ring-1 ring-inset ring-amber-400/30 dark:bg-amber-400/10 dark:text-amber-100 dark:ring-amber-400/20"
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
  return "bg-slate-200/80 text-slate-700 dark:bg-slate-700/60 dark:text-slate-200";
}
