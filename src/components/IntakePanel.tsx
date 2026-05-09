import { Bot, EyeOff } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { AgentBrief, ChatMessage } from "../types";

interface Props {
  chat: ChatMessage[];
  brief: AgentBrief;
  onSend: (text: string) => void;
  disabled?: boolean;
}

export default function IntakePanel({ chat, brief, onSend, disabled = false }: Props) {
  const scrollEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chat]);

  return (
    <aside className="flex min-h-0 flex-col border-r border-[var(--glass-1-border)] bg-white/20 dark:bg-slate-950/20">
      <SectionHeader title="Intake" subtitle="Conversation → brief" />
      <div className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto p-3">
        <ChatWithBrief chat={chat} brief={brief} />
        <div ref={scrollEndRef} />
      </div>

      <Composer onSend={onSend} disabled={disabled} />
    </aside>
  );
}

function ChatWithBrief({ chat, brief }: { chat: ChatMessage[]; brief: AgentBrief }) {
  const briefAfter = chat.reduce((last, m, i) => m.role === "assistant" ? i : last, -1);
  return (
    <>
      {chat.map((m, i) => (
        <div key={m.id}>
          <Message message={m} />
          {i === briefAfter && (
            <div className="mt-2">
              <BriefCard brief={brief} />
            </div>
          )}
        </div>
      ))}
    </>
  );
}

function SectionHeader({
  title,
  subtitle,
}: {
  title: string;
  subtitle: string;
}) {
  return (
    <div className="flex items-baseline justify-between border-b border-[var(--glass-1-border)] px-3 py-2.5">
      <h2 className="text-[13px] font-semibold">{title}</h2>
      <span className="text-[10px] text-slate-500 dark:text-slate-500">
        {subtitle}
      </span>
    </div>
  );
}

function Message({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl bg-white/70 px-3 py-1.5 text-[12px] leading-relaxed text-slate-900 ring-1 ring-inset ring-slate-200/60 backdrop-blur-sm dark:bg-slate-800/50 dark:text-slate-100 dark:ring-slate-700/40">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-start gap-1.5">
      <div className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[var(--cp-accent)]/12 ring-1 ring-inset ring-[var(--cp-accent)]/25">
        <Bot size={11} className="text-[var(--cp-accent)]" />
      </div>
      <div className="cp-gradient-tint max-w-[85%] whitespace-pre-wrap rounded-2xl px-3 py-1.5 text-[12px] leading-relaxed text-slate-800 dark:text-slate-100">
        {message.content}
      </div>
    </div>
  );
}

function BriefCard({ brief }: { brief: AgentBrief }) {
  return (
    <div className="glass-2 glass-sheen rounded-xl">
      <div className="flex items-center justify-between border-b border-[var(--glass-1-border)] px-3 py-2">
        <div className="flex items-center gap-1.5">
          <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-700 dark:bg-emerald-400/15 dark:text-emerald-300">
            AgentBrief
          </span>
          <span className="font-mono text-[10px] text-slate-500">
            {brief.brief_id}
          </span>
        </div>
        <span className="text-[10px] text-slate-500">
          conf {(brief.program.confidence * 100).toFixed(0)}%
        </span>
      </div>

      <div className="relative z-[1] space-y-2.5 px-3 py-2.5 text-[11.5px]">
        <div>
          <div className="text-[10px] uppercase tracking-wide text-slate-500">
            Program
          </div>
          <div className="mt-0.5 font-medium text-slate-900 dark:text-slate-100">
            {brief.program.display_name}
          </div>
          <div className="text-[10.5px] text-slate-600 dark:text-slate-400">
            {brief.program.agency}
          </div>
          <div className="mt-1 text-[10.5px] leading-relaxed text-slate-600 dark:text-slate-400">
            <span className="text-amber-600 dark:text-amber-300">
              Likely eligible
            </span>{" "}
            · {brief.program.rationale}
          </div>
        </div>

        <div>
          <div className="text-[10px] uppercase tracking-wide text-slate-500">
            Goal URL
          </div>
          <div className="mt-0.5 truncate font-mono text-[10.5px] text-sky-600 dark:text-sky-300">
            {brief.goal_url}
          </div>
        </div>

        <div>
          <div className="text-[10px] uppercase tracking-wide text-slate-500">
            Hard constraints
          </div>
          <ul className="mt-1 space-y-1">
            {brief.hard_constraints.map((c) => (
              <li
                key={c}
                className="flex gap-1.5 rounded-md bg-rose-500/10 px-2 py-1 text-[10.5px] text-rose-700 ring-1 ring-inset ring-rose-500/20 dark:bg-rose-500/5 dark:text-rose-200 dark:ring-rose-500/20"
              >
                <span className="mt-0.5 text-rose-500 dark:text-rose-400">●</span>
                <span className="leading-snug">{c}</span>
              </li>
            ))}
          </ul>
        </div>

        <div>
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
                  <span className="text-slate-900 dark:text-slate-200">
                    {String(v)}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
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

function Composer({
  onSend,
  disabled,
}: {
  onSend: (text: string) => void;
  disabled: boolean;
}) {
  const [text, setText] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const submit = () => {
    const trimmed = text.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setText("");
    textareaRef.current?.focus();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  };

  return (
    <div className="border-t border-[var(--glass-1-border)] bg-white/30 p-2.5 backdrop-blur-sm dark:bg-slate-900/30">
      <div className="flex items-end gap-2 rounded-lg border border-[var(--glass-2-border)] bg-white/60 px-2.5 py-1.5 focus-within:border-[var(--cp-accent)] dark:bg-slate-950/60">
        <textarea
          ref={textareaRef}
          rows={1}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={disabled ? "Agent is running…" : "Ask a follow-up or answer questions above…"}
          disabled={disabled}
          className="flex-1 resize-none bg-transparent text-[12px] text-slate-900 placeholder:text-slate-400 focus:outline-none disabled:opacity-50 dark:text-slate-100 dark:placeholder:text-slate-600"
        />
        <button
          type="button"
          onClick={submit}
          disabled={disabled || !text.trim()}
          className="cp-gradient-tint rounded-md px-2.5 py-1 text-[11px] font-medium text-slate-800 disabled:opacity-40 dark:text-slate-100"
        >
          {disabled ? "…" : "Send"}
        </button>
      </div>
      <p className="mt-1.5 px-1 text-[9.5px] leading-relaxed text-slate-500">
        Estimates for demo only. Not a legal determination — confirm before
        submitting.
      </p>
    </div>
  );
}
