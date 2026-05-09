import { ShieldCheck } from "lucide-react";
import type { StoppedReason, TraceEvent } from "../types";

interface Props {
  trace: TraceEvent[];
  stoppedBecause?: StoppedReason;
}

interface StepInfo {
  stepId: number;
  tone: "action" | "failed" | "promoted" | "budget";
}

function toSteps(trace: TraceEvent[]): StepInfo[] {
  const map = new Map<
    number,
    { hasFailed: boolean; hasPromotion: boolean; hasBudget: boolean }
  >();
  for (const e of trace) {
    if (!map.has(e.step_id)) {
      map.set(e.step_id, { hasFailed: false, hasPromotion: false, hasBudget: false });
    }
    const s = map.get(e.step_id)!;
    if (
      e.kind === "verification" &&
      (e.verdict === "FAILED_SILENT" || e.verdict === "FAILED_VISIBLE")
    ) {
      s.hasFailed = true;
    }
    if (e.kind === "promotion") s.hasPromotion = true;
    if (e.kind === "budget") s.hasBudget = true;
  }
  return Array.from(map.entries())
    .sort(([a], [b]) => a - b)
    .map(([stepId, { hasFailed, hasPromotion, hasBudget }]) => ({
      stepId,
      tone: (hasFailed
        ? "failed"
        : hasPromotion
          ? "promoted"
          : hasBudget
            ? "budget"
            : "action") as StepInfo["tone"],
    }));
}

const CHIP_CLS: Record<StepInfo["tone"], string> = {
  action:   "bg-[var(--cp-accent)]/70   ring-[var(--cp-accent)]/40",
  failed:   "bg-rose-500/75             ring-rose-400/40",
  promoted: "bg-violet-500/75           ring-violet-400/40",
  budget:   "bg-slate-500/75            ring-slate-400/40",
};

export default function Timeline({ trace, stoppedBecause }: Props) {
  const steps = toSteps(trace);
  const showReviewGate = stoppedBecause === "review_screen_reached";

  return (
    <div>
      <div className="mb-2 flex items-center gap-2">
        <span className="text-[9.5px] uppercase tracking-wide text-slate-500">
          Steps
        </span>
        <span className="font-mono text-[9.5px] text-slate-400 dark:text-slate-600">
          {steps.length}{showReviewGate ? " + review gate" : ""}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-1">
        {steps.length === 0 ? (
          <div className="flex h-7 items-center gap-1 rounded-md border border-dashed border-slate-300 px-3 text-[9.5px] text-slate-400 dark:border-slate-700 dark:text-slate-600">
            waiting for agent steps
          </div>
        ) : (
          steps.map((step) => (
            <div
              key={step.stepId}
              title={`step ${step.stepId} · ${step.tone}`}
              className={`flex h-7 w-7 items-center justify-center rounded-md ring-1 ring-inset ${CHIP_CLS[step.tone]}`}
            >
              <span className="font-mono text-[9px] font-semibold text-white/90">
                {step.stepId}
              </span>
            </div>
          ))
        )}

        {showReviewGate && (
          <>
            <span className="mx-0.5 text-slate-300 dark:text-slate-700">·</span>
            <div
              className="flex h-7 w-7 animate-pulse items-center justify-center rounded-md bg-emerald-500/15 ring-1 ring-inset ring-emerald-500/50"
              title="Stopped at review screen — awaiting human review"
            >
              <ShieldCheck size={13} className="text-emerald-600 dark:text-emerald-400" />
            </div>
          </>
        )}
      </div>
    </div>
  );
}
