import type { KernelSession } from "../types";

export default function LiveView({ session }: { session: KernelSession }) {
  return (
    <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900 dark:shadow-none">
      <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-2.5 py-1.5 dark:border-slate-800 dark:bg-slate-900/80">
        <div className="flex items-center gap-1.5 text-[10px]">
          <Dot />
          <span className="text-slate-700 dark:text-slate-300">
            Kernel live view
          </span>
          <span className="font-mono text-slate-500">·</span>
          <span className="font-mono text-slate-500">{session.session_id}</span>
        </div>
        <div className="hidden items-center gap-1.5 text-[10px] text-slate-500 sm:flex">
          {session.stealth && (
            <span className="rounded bg-slate-200 px-1 py-0.5 dark:bg-slate-800">
              stealth
            </span>
          )}
          <span className="hidden md:inline">cdp · {short(session.cdp_ws_url)}</span>
        </div>
      </div>

      {/* Placeholder for the live view iframe — wire to session.live_view_url */}
      <div className="relative aspect-video max-h-[28vh] bg-gradient-to-br from-slate-100 via-white to-slate-100 dark:from-slate-900 dark:via-slate-950 dark:to-slate-900">
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="text-center">
            <div className="mx-auto mb-1.5 h-6 w-6 rounded-full border-2 border-slate-300 border-t-indigo-500 motion-safe:animate-spin dark:border-slate-700 dark:border-t-indigo-400" />
            <div className="text-[11px] text-slate-500 dark:text-slate-400">
              Streaming{" "}
              <span className="font-mono text-slate-500">
                {short(session.live_view_url)}
              </span>
            </div>
          </div>
        </div>

        {/* Mock browser chrome decoration */}
        <div className="absolute left-2 right-2 top-2 flex items-center gap-1.5 rounded-md border border-slate-200 bg-white/80 px-1.5 py-1 text-[10px] text-slate-500 backdrop-blur dark:border-slate-800 dark:bg-slate-900/80">
          <span className="flex gap-1">
            <span className="h-1.5 w-1.5 rounded-full bg-rose-400/70" />
            <span className="h-1.5 w-1.5 rounded-full bg-amber-400/70" />
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400/70" />
          </span>
          <span className="truncate font-mono">
            getcalfresh.org/apply/review
          </span>
        </div>
      </div>
    </div>
  );
}

function Dot() {
  return (
    <span className="relative flex h-1.5 w-1.5">
      <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />
      <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-400" />
    </span>
  );
}

function short(url: string | undefined) {
  if (!url) return "—";
  return url.replace(/^https?:\/\//, "").replace(/^wss?:\/\//, "");
}
