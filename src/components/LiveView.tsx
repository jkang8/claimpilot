import { MonitorPlay } from "lucide-react";
import type { KernelSession } from "../types";

export default function LiveView({ session }: { session: KernelSession }) {
  return (
    <div className="cp-gradient-border rounded-lg p-px shadow-md dark:shadow-black/30">
      <div className="glass-2 overflow-hidden rounded-[7px]">
      <div className="flex min-w-0 items-center justify-between border-b border-[var(--glass-1-border)] bg-white/40 px-2.5 py-1.5 dark:bg-slate-900/40">
        <div className="flex min-w-0 items-center gap-1.5 text-[10px]">
          <Dot />
          <MonitorPlay size={11} className="shrink-0 text-slate-500 dark:text-slate-400" />
          <span className="shrink-0 text-slate-700 dark:text-slate-300">
            Live browser
          </span>
          <span className="shrink-0 font-mono text-slate-500">·</span>
          <span className="truncate font-mono text-slate-500">{session.session_id}</span>
        </div>
        <div className="ml-2 hidden min-w-0 shrink-0 items-center gap-1.5 text-[10px] text-slate-500 sm:flex">
          {session.stealth && (
            <span className="shrink-0 rounded bg-slate-200 px-1 py-0.5 dark:bg-slate-800">
              stealth
            </span>
          )}
          <span className="hidden max-w-[180px] truncate md:inline">cdp · {short(session.cdp_ws_url)}</span>
        </div>
      </div>

      <div className="relative aspect-video max-h-[28vh] bg-gradient-to-br from-slate-100 via-white to-slate-100 dark:from-slate-900 dark:via-slate-950 dark:to-slate-900">
        {embeddedLive(session.live_view_url) ? (
          <div className="relative h-full min-h-[160px] w-full">
            <iframe
              title="Hosted browser stream"
              src={session.live_view_url}
              className="relative z-[1] h-full min-h-[160px] w-full border-0"
              referrerPolicy="no-referrer-when-downgrade"
              sandbox="allow-scripts allow-same-origin allow-forms allow-downloads allow-popups allow-popups-to-escape-sandbox allow-modals allow-presentation"
              allow="autoplay; clipboard-read; clipboard-write; fullscreen; display-capture"
            />
            <div className="absolute bottom-2 right-2 z-[2] rounded-md bg-white/95 px-2 py-1 text-[10px] shadow dark:bg-slate-900/95">
              <a
                href={session.live_view_url}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-indigo-600 hover:underline dark:text-indigo-400"
              >
                Open stream in tab
              </a>
              <span className="mx-1.5 text-slate-400">·</span>
              <span className="text-slate-600 dark:text-slate-400">
                If blank, widen CSP (<code className="text-[9px]">frame-src</code> /{" "}
                <code className="text-[9px]">connect-src</code>) or open tab
              </span>
            </div>
          </div>
        ) : (
          <>
            <div className="absolute inset-0 flex items-center justify-center px-6">
              <div className="max-w-xs text-center">
                <PlaceholderGlyph />
                <div className="mt-3 text-[11px] leading-snug text-slate-600 dark:text-slate-400">
                  {session.live_view_url
                    ? "This stream URL isn’t embedded here (unsupported scheme or about: stub). Use your provider’s UI or open it below."
                    : "Run a real browser session (uncheck dry run) so Lightcone returns a stream URL."}
                </div>
                {tabOpenable(session.live_view_url) ? (
                  <a
                    href={session.live_view_url}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-3 inline-block rounded-md bg-indigo-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-indigo-500 dark:bg-indigo-500 dark:hover:bg-indigo-400"
                  >
                    Open live view
                  </a>
                ) : null}
              </div>
            </div>
            <div className="absolute left-2 right-2 top-2 flex items-center gap-1.5 rounded-md border border-slate-200 bg-white/80 px-1.5 py-1 text-[10px] text-slate-500 backdrop-blur dark:border-slate-800 dark:bg-slate-900/80">
              <span className="flex gap-1">
                <span className="h-1.5 w-1.5 rounded-full bg-rose-400/70" />
                <span className="h-1.5 w-1.5 rounded-full bg-amber-400/70" />
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400/70" />
              </span>
              <span className="truncate font-mono">{short(session.live_view_url)}</span>
            </div>
          </>
        )}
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

function PlaceholderGlyph() {
  return (
    <div
      aria-hidden
      className="mx-auto flex h-12 w-[4.75rem] items-center justify-center rounded-lg border border-slate-300 bg-white text-slate-400 shadow-sm dark:border-slate-600 dark:bg-slate-800/80 dark:text-slate-500"
    >
      <svg width="28" height="22" viewBox="0 0 28 22" fill="none" className="opacity-80">
        <rect x="1" y="2" width="26" height="16" rx="2" stroke="currentColor" strokeWidth="1.5" />
        <path d="M1 6h26" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="6" cy="4.5" r="0.9" fill="currentColor" />
        <circle cx="8.5" cy="4.5" r="0.9" fill="currentColor" />
        <circle cx="11" cy="4.5" r="0.9" fill="currentColor" />
      </svg>
    </div>
  );
}

/** Embed http(s) streams; skip about:/blob: and empty (mock + dry-run). */
function embeddedLive(url: string) {
  const u = url.trim();
  if (!u || u.startsWith("about:") || u.startsWith("blob:") || u.startsWith("data:")) {
    return false;
  }
  return /^https?:\/\//i.test(u);
}

function tabOpenable(url: string) {
  const u = url.trim();
  return /^https?:\/\//i.test(u);
}
