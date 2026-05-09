import { Bot, EyeOff } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  WORKFLOW_STEPS,
  deriveWorkflowPhase,
  mfaChatPrompt,
  operatorInputChatPrompt,
  workflowStepStatuses,
  type WorkflowStepStatus,
} from "../workflowModel";
import type { AgentBrief, ChatMessage, RunResult } from "../types";

// ─── Playback constants ───────────────────────────────────────────────────────
const WORD_MS = 28;
const THINK_MS = 1100;

function sleep(ms: number) {
  return new Promise<void>((r) => setTimeout(r, ms));
}

// ─── Playback hook ────────────────────────────────────────────────────────────
interface Playback {
  visibleMessages: ChatMessage[];
  thinking: boolean;
  streamText: string | null;
  briefVisible: boolean;
}

function useChatPlayback(
  chat: ChatMessage[],
  onConfirm: (() => void) | undefined,
): Playback {
  const [visibleMessages, setVisible] = useState<ChatMessage[]>([]);
  const [thinking, setThinking] = useState(false);
  const [streamText, setStreamText] = useState<string | null>(null);
  const [briefVisible, setBriefVisible] = useState(false);

  const chatRef = useRef(chat);
  chatRef.current = chat;
  const onConfirmRef = useRef(onConfirm);
  onConfirmRef.current = onConfirm;

  const processedRef = useRef(0);
  const playingRef = useRef(false);
  const mountedRef = useRef(true);
  const initialBatchRef = useRef(-1);
  const seenAssistantRef = useRef(false);
  const confirmedRef = useRef(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (chat.length <= processedRef.current || playingRef.current) return;

    async function play() {
      playingRef.current = true;
      if (initialBatchRef.current < 0) {
        initialBatchRef.current = chatRef.current.length;
      }

      try {
        while (processedRef.current < chatRef.current.length) {
          if (!mountedRef.current) return;
          const idx = processedRef.current;
          const msg = chatRef.current[idx];
          const initial = idx < initialBatchRef.current;

          if (msg.role === "user") {
            if (initial) await sleep(idx === 0 ? 400 : 350);
            if (!mountedRef.current) return;
            setVisible((p) => [...p, msg]);
            processedRef.current++;
            if (seenAssistantRef.current && !confirmedRef.current) {
              confirmedRef.current = true;
              onConfirmRef.current?.();
            }
          } else {
            seenAssistantRef.current = true;
            if (initial) await sleep(550);
            if (!mountedRef.current) return;
            setThinking(true);
            await sleep(THINK_MS);
            if (!mountedRef.current) return;
            setThinking(false);

            const words = msg.content.split(" ");
            let text = "";
            for (const word of words) {
              if (!mountedRef.current) return;
              text += (text ? " " : "") + word;
              setStreamText(text);
              await sleep(WORD_MS);
            }
            if (!mountedRef.current) return;
            setStreamText(null);
            setVisible((p) => [...p, msg]);
            processedRef.current++;

            await sleep(350);
            if (!mountedRef.current) return;
            setBriefVisible(true);

            if (initial) await sleep(420);
          }
        }
      } finally {
        playingRef.current = false;
      }
    }

    void play();
  }, [chat.length]); // eslint-disable-line react-hooks/exhaustive-deps

  return { visibleMessages, thinking, streamText, briefVisible };
}

// ─── IntakePanel ──────────────────────────────────────────────────────────────
interface Props {
  chat: ChatMessage[];
  briefs: AgentBrief[];
  run: RunResult;
  dryRun: boolean;
  runLoading: boolean;
  bootstrapLoading: boolean;
  onChatSend?: (text: string) => void | Promise<void>;
  chatSending?: boolean;
  onConfirm?: () => void;
}

export default function IntakePanel({
  chat,
  briefs,
  run,
  dryRun,
  runLoading,
  bootstrapLoading,
  onChatSend,
  chatSending = false,
  onConfirm,
}: Props) {
  const scrollEndRef = useRef<HTMLDivElement>(null);

  const ctx = useMemo(
    () => ({ dryRun, runLoading, bootstrapLoading }),
    [dryRun, runLoading, bootstrapLoading],
  );
  const phase = useMemo(() => deriveWorkflowPhase(run, ctx), [run, ctx]);
  const stepStatuses = useMemo(() => workflowStepStatuses(run, ctx), [run, ctx]);

  // Merge workflow-injected messages (MFA prompts etc.) into the chat stream
  const mergedChat = useMemo(() => {
    const extra: ChatMessage[] = [];
    const ts = new Date().toISOString();
    if (phase === "two_factor_required") {
      extra.push({
        id: "wf-assist-mfa",
        role: "assistant",
        content: mfaChatPrompt(run.questions_for_user),
        ts,
      });
    } else if (phase === "needs_operator_input") {
      extra.push({
        id: "wf-assist-input",
        role: "assistant",
        content: operatorInputChatPrompt(run.questions_for_user),
        ts,
      });
    }
    return [...chat, ...extra];
  }, [chat, phase, run.questions_for_user]);

  // Pass mergedChat so workflow messages also animate through the playback
  const pb = useChatPlayback(mergedChat, onConfirm);

  const lastIsUser = pb.visibleMessages.at(-1)?.role === "user";
  const showThinking =
    pb.thinking || ((runLoading || chatSending) && lastIsUser && pb.streamText === null);

  useEffect(() => {
    scrollEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [pb.visibleMessages.length, pb.thinking, pb.briefVisible]);

  const composerDisabled = bootstrapLoading || chatSending || runLoading;
  const placeholder = runLoading
    ? "Agent is running…"
    : phase === "two_factor_required"
      ? "Paste the 6-digit email code…"
      : "Ask a follow-up or answer questions above…";

  return (
    <aside className="flex min-h-0 flex-col border-r border-[var(--glass-1-border)] bg-white/20 dark:bg-slate-950/20">
      <SectionHeader title="Intake" subtitle="Conversation → brief" phase={phase} />
      <div className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto p-3">
        <WorkflowStrip statuses={stepStatuses} />
        <ChatWithBrief
          visibleMessages={pb.visibleMessages}
          streamText={pb.streamText}
          thinking={showThinking}
          briefs={briefs}
          briefVisible={pb.briefVisible}
        />
        <div ref={scrollEndRef} />
      </div>
      <Composer onSend={onChatSend} disabled={composerDisabled} placeholder={placeholder} />
    </aside>
  );
}

// ─── Workflow strip ───────────────────────────────────────────────────────────
function WorkflowStrip({ statuses }: { statuses: WorkflowStepStatus[] }) {
  return (
    <div className="glass-2 rounded-lg border border-[var(--glass-1-border)] px-2.5 py-2">
      <div className="text-[9px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
        Run workflow
      </div>
      <ol className="mt-1.5 list-none space-y-0.5">
        {WORKFLOW_STEPS.map((step, i) => {
          const st = statuses[i];
          const mark = st === "done" ? "✓" : st === "current" ? "●" : "○";
          const rowCls =
            st === "done"
              ? "text-emerald-700 dark:text-emerald-400"
              : st === "current"
                ? "text-slate-900 dark:text-slate-100"
                : "text-slate-400 dark:text-slate-500";
          return (
            <li key={step.id} className={`flex gap-1.5 text-[10px] leading-snug ${rowCls}`}>
              <span className="w-3 shrink-0 font-mono text-[9px] opacity-90">{mark}</span>
              <span>
                <span className="font-medium">{step.title}</span>
                <span className="text-slate-500 dark:text-slate-500"> — {step.blurb}</span>
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

// ─── Chat rendering ───────────────────────────────────────────────────────────
interface ChatWithBriefProps {
  visibleMessages: ChatMessage[];
  streamText: string | null;
  thinking: boolean;
  briefs: AgentBrief[];
  briefVisible: boolean;
}

function ChatWithBrief({
  visibleMessages,
  streamText,
  thinking,
  briefs,
  briefVisible,
}: ChatWithBriefProps) {
  const lastAssistantIdx = visibleMessages.reduce(
    (last, m, i) => (m.role === "assistant" ? i : last),
    -1,
  );

  return (
    <>
      {visibleMessages.map((m, i) => (
        <div key={m.id}>
          {m.role === "user" ? (
            <FadeIn>
              <UserBubble message={m} />
            </FadeIn>
          ) : (
            <AssistantBubble message={m} />
          )}
          {i === lastAssistantIdx && briefVisible && (
            <div className="mt-2">
              <FadeIn>
                <BriefCard briefs={briefs} />
              </FadeIn>
            </div>
          )}
        </div>
      ))}

      {streamText !== null && (
        <FadeIn key="stream-bubble">
          <StreamingBubble content={streamText} />
        </FadeIn>
      )}

      {thinking && streamText === null && (
        <FadeIn key="thinking-bubble">
          <ThinkingBubble />
        </FadeIn>
      )}
    </>
  );
}

// ─── Bubble components ────────────────────────────────────────────────────────
function UserBubble({ message }: { message: ChatMessage }) {
  return (
    <div className="flex justify-end">
      <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl bg-white/70 px-3 py-1.5 text-[12px] leading-relaxed text-slate-900 ring-1 ring-inset ring-slate-200/60 backdrop-blur-sm dark:bg-slate-800/50 dark:text-slate-100 dark:ring-slate-700/40">
        {message.content}
      </div>
    </div>
  );
}

function AssistantBubble({ message }: { message: ChatMessage }) {
  return (
    <div className="flex items-start gap-1.5">
      <BotAvatar />
      <div className="cp-gradient-tint max-w-[85%] whitespace-pre-wrap rounded-2xl px-3 py-1.5 text-[12px] leading-relaxed text-slate-800 dark:text-slate-100">
        {message.content}
      </div>
    </div>
  );
}

function StreamingBubble({ content }: { content: string }) {
  return (
    <div className="flex items-start gap-1.5">
      <BotAvatar />
      <div className="cp-gradient-tint max-w-[85%] rounded-2xl px-3 py-1.5 text-[12px] leading-relaxed text-slate-800 dark:text-slate-100">
        <span className="whitespace-pre-wrap">{content}</span>
        <span className="ml-px inline-block h-[0.85em] w-[2px] translate-y-[0.05em] animate-pulse rounded-sm bg-current opacity-50 align-middle" />
      </div>
    </div>
  );
}

function ThinkingBubble() {
  return (
    <div className="flex items-start gap-1.5">
      <BotAvatar />
      <div className="cp-gradient-tint flex items-center gap-[5px] rounded-2xl px-3 py-[9px]">
        {[0, 160, 320].map((delay) => (
          <span
            key={delay}
            className="inline-block h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400 dark:bg-slate-500"
            style={{ animationDelay: `${delay}ms` }}
          />
        ))}
      </div>
    </div>
  );
}

function BotAvatar() {
  return (
    <div className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[var(--cp-accent)]/12 ring-1 ring-inset ring-[var(--cp-accent)]/25">
      <Bot size={11} className="text-[var(--cp-accent)]" />
    </div>
  );
}

// ─── Fade-in wrapper ──────────────────────────────────────────────────────────
function FadeIn({ children }: { children: React.ReactNode }) {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const raf = requestAnimationFrame(() => setVisible(true));
    return () => cancelAnimationFrame(raf);
  }, []);
  return (
    <div
      style={{
        opacity: visible ? 1 : 0,
        transform: visible ? "translateY(0)" : "translateY(6px)",
        transition: "opacity 0.25s ease, transform 0.25s ease",
      }}
    >
      {children}
    </div>
  );
}

// ─── Section header ───────────────────────────────────────────────────────────
function SectionHeader({
  title,
  subtitle,
  phase,
}: {
  title: string;
  subtitle: string;
  phase: string;
}) {
  return (
    <div className="border-b border-[var(--glass-1-border)] px-3 py-2.5">
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="text-[13px] font-semibold">{title}</h2>
        <span className="shrink-0 text-[10px] text-slate-500 dark:text-slate-500">{subtitle}</span>
      </div>
      <div className="mt-1 font-mono text-[9px] text-slate-500 dark:text-slate-500">
        phase · {phase}
      </div>
    </div>
  );
}

// ─── Brief card ───────────────────────────────────────────────────────────────
const CONSTRAINT_BASE = 340;
const CONSTRAINT_STEP = 140;

function BriefCard({ briefs }: { briefs: AgentBrief[] }) {
  const [activeIdx, setActiveIdx] = useState(0);
  const brief = briefs[Math.min(activeIdx, briefs.length - 1)];
  const fieldDelay = CONSTRAINT_BASE + brief.hard_constraints.length * CONSTRAINT_STEP + 80;

  return (
    <div className="glass-2 glass-sheen rounded-xl">
      {/* Tab / header row */}
      <div className="flex items-stretch border-b border-[var(--glass-1-border)]">
        {briefs.length > 1 ? (
          <>
            {briefs.map((b, i) => (
              <button
                key={b.brief_id}
                type="button"
                onClick={() => setActiveIdx(i)}
                className={[
                  "relative px-3 py-2 text-[11px] font-medium transition-colors",
                  activeIdx === i
                    ? "text-[var(--cp-accent)]"
                    : "text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200",
                ].join(" ")}
              >
                {b.program.display_name}
                {activeIdx === i && (
                  <span className="cp-gradient absolute bottom-0 left-0 right-0 h-[2px] rounded-full" />
                )}
              </button>
            ))}
            <span className="ml-auto flex items-center pr-3 text-[10px] text-slate-500">
              conf {(brief.program.confidence * 100).toFixed(0)}%
            </span>
          </>
        ) : (
          <>
            <div className="flex flex-1 items-center gap-1.5 px-3 py-2">
              <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-700 dark:bg-emerald-400/15 dark:text-emerald-300">
                AgentBrief
              </span>
              <span className="font-mono text-[10px] text-slate-500">{brief.brief_id}</span>
            </div>
            <span className="flex items-center pr-3 text-[10px] text-slate-500">
              conf {(brief.program.confidence * 100).toFixed(0)}%
            </span>
          </>
        )}
      </div>

      {/* Content — keyed to activeIdx so BriefSection timers reset on tab switch */}
      <div key={activeIdx} className="relative z-[1] space-y-2.5 px-3 py-2.5 text-[11.5px]">
        <BriefSection delay={60}>
          <div className="text-[10px] uppercase tracking-wide text-slate-500">Program</div>
          <div className="mt-0.5 font-medium text-slate-900 dark:text-slate-100">
            {brief.program.display_name}
          </div>
          <div className="text-[10.5px] text-slate-600 dark:text-slate-400">
            {brief.program.agency}
          </div>
          <div className="mt-1 text-[10.5px] leading-relaxed text-slate-600 dark:text-slate-400">
            <span className="text-amber-600 dark:text-amber-300">Likely eligible</span> ·{" "}
            {brief.program.rationale}
          </div>
        </BriefSection>

        <BriefSection delay={200}>
          <div className="text-[10px] uppercase tracking-wide text-slate-500">Goal URL</div>
          <div className="mt-0.5 truncate font-mono text-[10.5px] text-sky-600 dark:text-sky-300">
            {brief.goal_url}
          </div>
        </BriefSection>

        <BriefSection delay={300}>
          <div className="text-[10px] uppercase tracking-wide text-slate-500">
            Hard constraints
          </div>
          <ul className="mt-1 space-y-1">
            {brief.hard_constraints.map((c, i) => (
              <li key={c}>
                <BriefSection delay={CONSTRAINT_BASE + i * CONSTRAINT_STEP}>
                  <div className="cp-gradient-tint flex gap-1.5 rounded-md px-2 py-1 text-[10.5px] text-slate-700 dark:text-slate-200">
                    <span className="mt-0.5 shrink-0 text-[var(--cp-accent-warm)]">●</span>
                    <span className="leading-snug">{c}</span>
                  </div>
                </BriefSection>
              </li>
            ))}
          </ul>
        </BriefSection>

        <BriefSection delay={fieldDelay}>
          <div className="text-[10px] uppercase tracking-wide text-slate-500">
            Field mapping
          </div>
          <div className="mt-1 grid grid-cols-1 gap-px overflow-hidden rounded-md bg-[var(--glass-1-border)] font-mono text-[10.5px]">
            {Object.entries(brief.field_mapping).map(([k, v]) => (
              <div
                key={k}
                className="flex items-center justify-between bg-white/70 px-2 py-1 dark:bg-slate-900/60"
              >
                <span className="text-slate-500 dark:text-slate-400">{k}</span>
                {String(v) === "[REDACTED]" ? (
                  <RedactionBar />
                ) : (
                  <span className="text-slate-900 dark:text-slate-200">{String(v)}</span>
                )}
              </div>
            ))}
          </div>
        </BriefSection>
      </div>
    </div>
  );
}

function BriefSection({ children, delay }: { children: React.ReactNode; delay: number }) {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => requestAnimationFrame(() => setVisible(true)), delay);
    return () => clearTimeout(t);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div
      style={{
        opacity: visible ? 1 : 0,
        transform: visible ? "translateY(0)" : "translateY(4px)",
        transition: "opacity 0.22s ease, transform 0.22s ease",
      }}
    >
      {children}
    </div>
  );
}

function RedactionBar() {
  return (
    <span className="flex items-center gap-1">
      <EyeOff size={9} className="text-slate-400 dark:text-slate-600" />
      <span
        aria-label="redacted"
        className="inline-block h-3 w-16 select-none rounded-[2px]"
        style={{
          backgroundColor: "#09090b",
          backgroundImage:
            "radial-gradient(circle, rgba(255,255,255,0.07) 1px, transparent 1px)",
          backgroundSize: "3px 3px",
        }}
      />
    </span>
  );
}

// ─── Composer ─────────────────────────────────────────────────────────────────
function Composer({
  onSend,
  disabled,
  placeholder,
}: {
  onSend?: (text: string) => void | Promise<void>;
  disabled?: boolean;
  placeholder: string;
}) {
  const [draft, setDraft] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const submit = useCallback(async () => {
    const t = draft.trim();
    if (!t || !onSend || disabled) return;
    setDraft("");
    await onSend(t);
    textareaRef.current?.focus();
  }, [draft, disabled, onSend]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submit();
    }
  };

  return (
    <div className="border-t border-[var(--glass-1-border)] bg-white/30 p-2.5 backdrop-blur-sm dark:bg-slate-900/30">
      <div className="flex items-end gap-2 rounded-lg border border-[var(--glass-2-border)] bg-white/60 px-2.5 py-1.5 focus-within:border-[var(--cp-accent)] dark:bg-slate-950/60">
        <textarea
          ref={textareaRef}
          rows={1}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          className="flex-1 resize-none bg-transparent text-[12px] text-slate-900 placeholder:text-slate-400 focus:outline-none disabled:opacity-50 dark:text-slate-100 dark:placeholder:text-slate-600"
        />
        <button
          type="button"
          onClick={() => void submit()}
          disabled={disabled || !onSend || !draft.trim()}
          className="cp-gradient-tint rounded-md px-2.5 py-1 text-[11px] font-medium text-slate-800 disabled:opacity-40 dark:text-slate-100"
        >
          {disabled ? "…" : "Send"}
        </button>
      </div>
      <p className="mt-1.5 px-1 text-[9.5px] leading-relaxed text-slate-500">
        Estimates for demo only. Not a legal determination — confirm before submitting.
      </p>
    </div>
  );
}
