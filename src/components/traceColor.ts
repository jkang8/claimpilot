import type { TraceEvent } from "../types";

export interface TraceColor {
  bar: string; // background for timeline bar
  dot: string; // bg color for the side rail dot
  pill: string; // bg + text for the kind pill
  ring: string; // ring color for the event card
  label: string;
}

export function eventColor(e: TraceEvent): TraceColor {
  switch (e.kind) {
    case "action":
      return {
        bar: "bg-slate-400/80 dark:bg-slate-500/70",
        dot: "bg-slate-400 dark:bg-slate-400",
        pill:
          "bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-200",
        ring: "ring-slate-300/60 dark:ring-slate-700/60",
        label: "action",
      };
    case "verification":
      if (e.verdict === "SUCCESS")
        return {
          bar: "bg-amber-400",
          dot: "bg-amber-400",
          pill:
            "bg-amber-400/20 text-amber-800 dark:bg-amber-400/15 dark:text-amber-300",
          ring: "ring-amber-500/30",
          label: "verify · success",
        };
      if (e.verdict === "FAILED_VISIBLE")
        return {
          bar: "bg-orange-500",
          dot: "bg-orange-500",
          pill:
            "bg-orange-500/15 text-orange-700 dark:bg-orange-500/15 dark:text-orange-300",
          ring: "ring-orange-500/30",
          label: "verify · failed_visible",
        };
      if (e.verdict === "FAILED_SILENT")
        return {
          bar: "bg-rose-500",
          dot: "bg-rose-500",
          pill:
            "bg-rose-500/15 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300",
          ring: "ring-rose-500/30",
          label: "verify · failed_silent",
        };
      return {
        bar: "bg-sky-400",
        dot: "bg-sky-400",
        pill:
          "bg-sky-500/15 text-sky-700 dark:bg-sky-500/15 dark:text-sky-300",
        ring: "ring-sky-500/30",
        label: "verify · ambiguous",
      };
    case "promotion":
      return {
        bar: "bg-violet-500",
        dot: "bg-violet-500",
        pill:
          "bg-violet-500/15 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300",
        ring: "ring-violet-500/40",
        label: "promotion",
      };
    case "budget":
      return {
        bar: e.exhausted
          ? "bg-slate-700 dark:bg-slate-100"
          : "bg-slate-500 dark:bg-slate-300",
        dot: "bg-slate-500 dark:bg-slate-300",
        pill:
          "bg-slate-200 text-slate-700 dark:bg-slate-200/15 dark:text-slate-200",
        ring: "ring-slate-400/30 dark:ring-slate-300/30",
        label: e.exhausted ? "budget · exhausted" : "budget",
      };
  }
}
