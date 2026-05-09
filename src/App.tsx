import { useCallback, useEffect, useRef, useState } from "react";
import { fetchRunEnvelope, streamRunEnvelope } from "./api/dashboard";
import IntakePanel from "./components/IntakePanel";
import RunPanel from "./components/RunPanel";
import { mockBrief, mockChat, mockResult } from "./mockData";
import type { AgentBrief, RunResult } from "./types";

type Theme = "light" | "dark";

const DEFAULT_FIXTURE = "oakland_snap";

function readInitialTheme(): Theme {
  if (typeof document !== "undefined" && document.documentElement.classList.contains("dark")) {
    return "dark";
  }
  return "light";
}

export default function App() {
  const [theme, setTheme] = useState<Theme>(readInitialTheme);

  const [brief, setBrief] = useState<AgentBrief>(mockBrief);
  const [run, setRun] = useState<RunResult>(mockResult);
  const [fixture] = useState(DEFAULT_FIXTURE);
  const [portalUrl] = useState<string | null>(null);
  const [dryRun, setDryRun] = useState(true);

  const [loadError, setLoadError] = useState<string | null>(null);
  const [bootstrapLoading, setBootstrapLoading] = useState(true);
  const [runLoading, setRunLoading] = useState(false);

  /** Dismiss stale `/api/run` replies (slow bootstrap dry-run vs faster live run). */
  const fetchGenRef = useRef(0);
  /** Abandon in-flight streamed live runs on unmount or when superseded. */
  const abortRunRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => abortRunRef.current?.abort();
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    try {
      localStorage.setItem("theme", theme);
    } catch (_) {
      /* ignore */
    }
  }, [theme]);

  useEffect(() => {
    let cancelled = false;
    const myGen = ++fetchGenRef.current;
    (async () => {
      setBootstrapLoading(true);
      try {
        const env = await fetchRunEnvelope({
          fixture,
          portal_url: portalUrl,
          dry_run: true,
          max_steps: 60,
        });
        if (cancelled || myGen !== fetchGenRef.current) return;
        setBrief(env.brief);
        setRun(env.run);
        setLoadError(null);
      } catch (e) {
        if (!cancelled && myGen === fetchGenRef.current) {
          setLoadError(e instanceof Error ? e.message : "Could not reach ClaimPilot API");
          setBrief(mockBrief);
          setRun(mockResult);
        }
      } finally {
        if (!cancelled) setBootstrapLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [fixture, portalUrl]);

  const handleRun = useCallback(async () => {
    const myGen = ++fetchGenRef.current;
    abortRunRef.current?.abort();
    const ac = new AbortController();
    abortRunRef.current = ac;
    setRunLoading(true);
    try {
      const entryUrlLive = dryRun
        ? null
        : (() => {
            const u = portalUrl?.trim();
            if (u && /^https?:\/\//i.test(u)) return u;
            return null;
          })();

      const body = {
        fixture,
        portal_url: portalUrl,
        dry_run: dryRun,
        max_steps: 60,
        entry_url: entryUrlLive,
      };

      let env;
      if (dryRun) {
        env = await fetchRunEnvelope(body);
      } else {
        env = await streamRunEnvelope(body, {
          signal: ac.signal,
          onStart: (snap) => {
            if (myGen !== fetchGenRef.current) return;
            setBrief(snap.brief);
            setRun(snap.run);
            setLoadError(null);
          },
          onSession: (snap) => {
            if (myGen !== fetchGenRef.current) return;
            setRun(snap.run);
          },
          onTrace: (snap) => {
            if (myGen !== fetchGenRef.current) return;
            setRun(snap.run);
          },
        });
      }

      if (myGen !== fetchGenRef.current) return;
      setBrief(env.brief);
      setRun(env.run);
      setLoadError(null);
    } catch (e) {
      if (myGen !== fetchGenRef.current) return;
      if (e instanceof Error && e.name === "AbortError") return;
      setLoadError(e instanceof Error ? e.message : "Run request failed");
    } finally {
      if (abortRunRef.current === ac) abortRunRef.current = null;
      setRunLoading(false);
    }
  }, [dryRun, fixture, portalUrl]);

  return (
    <div className="flex h-full flex-col bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <Header
        session={run.session.session_id}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
        apiStale={bootstrapLoading}
      />
      <main className="grid min-h-0 flex-1 grid-cols-1 sm:grid-cols-[minmax(240px,340px)_1fr]">
        <IntakePanel chat={mockChat} brief={brief} />
        <RunPanel
          result={run}
          fixture={fixture}
          dryRun={dryRun}
          runLoading={runLoading || bootstrapLoading}
          bootstrapLoading={bootstrapLoading}
          loadError={loadError}
          onDryRunChange={setDryRun}
          onRun={handleRun}
        />
      </main>
    </div>
  );
}

interface HeaderProps {
  session: string;
  theme: Theme;
  onToggleTheme: () => void;
  apiStale: boolean;
}

function Header({ session, theme, onToggleTheme, apiStale }: HeaderProps) {
  return (
    <header className="flex items-center justify-between border-b border-slate-200 bg-white/80 px-4 py-2.5 backdrop-blur dark:border-slate-800 dark:bg-slate-900/60">
      <div className="flex items-center gap-2.5">
        <div className="flex h-6 w-6 items-center justify-center rounded-md bg-indigo-500/15 ring-1 ring-indigo-400/40 dark:bg-indigo-500/20">
          <span className="text-xs font-semibold text-indigo-600 dark:text-indigo-300">
            C
          </span>
        </div>
        <div className="leading-tight">
          <div className="text-[13px] font-semibold tracking-tight">
            ClaimPilot
          </div>
          <div className="text-[10px] text-slate-500 dark:text-slate-400">
            AI-assisted navigation of government benefit portals · for demo
          </div>
        </div>
      </div>
      <div className="flex items-center gap-2 text-[10px] text-slate-500 dark:text-slate-400">
        <span className="hidden rounded-md border border-slate-200 bg-white px-1.5 py-1 font-mono sm:inline-block dark:border-slate-700 dark:bg-slate-800/60">
          {apiStale ? "api · …" : `session · ${session}`}
        </span>
        <span className="hidden items-center gap-1.5 sm:flex">
          <span className="relative flex h-1.5 w-1.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />
            <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-400" />
          </span>
          live
        </span>
        <ThemeToggle theme={theme} onToggle={onToggleTheme} />
      </div>
    </header>
  );
}

function ThemeToggle({
  theme,
  onToggle,
}: {
  theme: Theme;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
      title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
      className="flex h-7 w-7 items-center justify-center rounded-md border border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300 dark:hover:border-slate-500 dark:hover:text-slate-100"
    >
      {theme === "dark" ? <SunIcon /> : <MoonIcon />}
    </button>
  );
}

function SunIcon() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
    </svg>
  );
}
