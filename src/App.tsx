import { Moon, Sun } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { fetchRunEnvelope, streamRunEnvelope } from "./api/dashboard";
import IntakePanel from "./components/IntakePanel";
import RunPanel from "./components/RunPanel";
import { mockBrief, mockChat, skeletonRunResult } from "./mockData";
import type { AgentBrief, ChatMessage, RunResult } from "./types";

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
  const [run, setRun] = useState<RunResult>(skeletonRunResult);
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>(mockChat);
  const [fixture] = useState(DEFAULT_FIXTURE);
  const [portalUrl] = useState<string | null>(null);

  const [loadError, setLoadError] = useState<string | null>(null);
  const [bootstrapLoading, setBootstrapLoading] = useState(true);
  const [runLoading, setRunLoading] = useState(false);

  const fetchGenRef = useRef(0);
  const abortRunRef = useRef<AbortController | null>(null);
  /** Tracks which run_id's questions have already been pushed to chat. */
  const surfacedRunRef = useRef<string | null>(null);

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
          max_steps: 10,
        });
        if (cancelled || myGen !== fetchGenRef.current) return;
        setBrief(env.brief);
        setRun(env.run);
        setChatHistory(mockChat);
        surfacedRunRef.current = null;
        setLoadError(null);
      } catch (e) {
        if (!cancelled && myGen === fetchGenRef.current) {
          setLoadError(e instanceof Error ? e.message : "Could not reach ClaimPilot API");
          setBrief(mockBrief);
          setRun(skeletonRunResult);
          setChatHistory(mockChat);
          surfacedRunRef.current = null;
        }
      } finally {
        if (!cancelled) setBootstrapLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [fixture, portalUrl]);

  /** Push agent questions into chat when a run pauses needing user input. */
  useEffect(() => {
    if (
      run.stopped_because === "needs_user_input" &&
      run.questions_for_user.length > 0 &&
      surfacedRunRef.current !== run.run_id
    ) {
      surfacedRunRef.current = run.run_id;
      const body = [
        "I've paused and need your input before I can continue:",
        "",
        ...run.questions_for_user.map((q) => `• ${q}`),
        "",
        "Reply below and I'll pick up from here.",
      ].join("\n");
      setChatHistory((prev) => [
        ...prev,
        {
          id: `agent_q_${run.run_id}`,
          role: "assistant" as const,
          content: body,
          ts: new Date().toISOString(),
        },
      ]);
    }
  }, [run]);

  const fireRun = useCallback(
    async (
      overrides: { user_answers?: Record<string, string> } = {},
    ) => {
      const myGen = ++fetchGenRef.current;
      abortRunRef.current?.abort();
      const ac = new AbortController();
      abortRunRef.current = ac;
      setRunLoading(true);

      const isDry = false;

      try {
        const entryUrlLive = isDry
          ? null
          : (() => {
              const u = portalUrl?.trim();
              if (u && /^https?:\/\//i.test(u)) return u;
              return null;
            })();

        const body = {
          fixture,
          portal_url: portalUrl,
          dry_run: isDry,
          max_steps: 10,
          entry_url: entryUrlLive,
          user_answers: overrides.user_answers,
        };

        let env;
        if (isDry) {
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
    },
    [fixture, portalUrl],
  );

  const handleRun = useCallback(() => fireRun(), [fireRun]);

  const handleSend = useCallback(
    (text: string) => {
      setChatHistory((prev) => [
        ...prev,
        {
          id: `user_${Date.now()}`,
          role: "user" as const,
          content: text,
          ts: new Date().toISOString(),
        },
      ]);
      void fireRun({ user_answers: { user_reply: text } });
    },
    [fireRun],
  );

  return (
    <div className="flex h-full flex-col text-slate-900 dark:text-slate-100">
      <Header
        session={run.session.session_id}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
        apiStale={bootstrapLoading}
      />
      <main className="grid min-h-0 flex-1 grid-cols-1 sm:grid-cols-[minmax(240px,340px)_1fr]">
        <IntakePanel
          chat={chatHistory}
          brief={brief}
          onSend={handleSend}
          disabled={runLoading}
        />
        <RunPanel
          result={run}
          fixture={fixture}
          runLoading={runLoading || bootstrapLoading}
          bootstrapLoading={bootstrapLoading}
          loadError={loadError}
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
    <header className="flex items-center justify-between border-b border-[var(--glass-1-border)] px-4 py-2.5 glass-1" style={{ borderRadius: 0 }}>
      <div className="flex items-center gap-2.5">
        <div className="cp-gradient flex h-6 w-6 items-center justify-center rounded-md shadow-sm">
          <span className="text-xs font-semibold text-white">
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
        <span className="hidden rounded-md border border-[var(--glass-2-border)] bg-white/40 px-1.5 py-1 font-mono backdrop-blur-sm sm:inline-block dark:bg-slate-800/30">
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
      className="flex h-7 w-7 items-center justify-center rounded-md border border-[var(--glass-2-border)] bg-white/40 text-slate-600 backdrop-blur-sm hover:bg-white/60 hover:text-slate-900 dark:bg-slate-800/30 dark:text-slate-300 dark:hover:bg-slate-700/50 dark:hover:text-slate-100"
    >
      {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
    </button>
  );
}
