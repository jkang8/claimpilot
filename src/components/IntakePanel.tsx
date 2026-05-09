import type { AgentBrief, ChatMessage } from "../types";

interface Props {
  chat: ChatMessage[];
  brief: AgentBrief;
}

export default function IntakePanel({ chat, brief }: Props) {
  return (
    <aside className="flex min-h-0 flex-col border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-950">
      <SectionHeader title="Intake" subtitle="Conversation → brief" />
      <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-3">
        <div className="flex flex-col gap-2">
          {chat.map((m) => (
            <Message key={m.id} message={m} />
          ))}
        </div>

        <BriefCard brief={brief} />
      </div>

      <Composer />
    </aside>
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
    <div className="flex items-baseline justify-between border-b border-slate-200 px-3 py-2.5 dark:border-slate-800">
      <h2 className="text-[13px] font-semibold">{title}</h2>
      <span className="text-[10px] text-slate-500 dark:text-slate-500">
        {subtitle}
      </span>
    </div>
  );
}

function Message({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[85%] rounded-2xl px-3 py-1.5 text-[12px] leading-relaxed ${
          isUser
            ? "bg-indigo-500 text-white dark:bg-indigo-500/90"
            : "bg-slate-100 text-slate-900 dark:bg-slate-800/80 dark:text-slate-100"
        }`}
      >
        {message.content}
      </div>
    </div>
  );
}

function BriefCard({ brief }: { brief: AgentBrief }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
      <div className="flex items-center justify-between border-b border-slate-200 px-3 py-2 dark:border-slate-800">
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

      <div className="space-y-2.5 px-3 py-2.5 text-[11.5px]">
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
          <div className="mt-1 grid grid-cols-1 gap-px overflow-hidden rounded-md bg-slate-200 font-mono text-[10.5px] dark:bg-slate-800/60">
            {Object.entries(brief.field_mapping).map(([k, v]) => (
              <div
                key={k}
                className="flex items-center justify-between bg-white px-2 py-1 dark:bg-slate-900/80"
              >
                <span className="text-slate-500 dark:text-slate-400">{k}</span>
                <span className="text-slate-900 dark:text-slate-200">
                  {String(v)}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function Composer() {
  return (
    <div className="border-t border-slate-200 bg-slate-50 p-2.5 dark:border-slate-800 dark:bg-slate-900/40">
      <div className="flex items-end gap-2 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 focus-within:border-indigo-500 dark:border-slate-700 dark:bg-slate-950">
        <textarea
          rows={1}
          placeholder="Ask a follow-up…"
          className="flex-1 resize-none bg-transparent text-[12px] text-slate-900 placeholder:text-slate-500 focus:outline-none dark:text-slate-100"
        />
        <button className="rounded-md bg-indigo-500 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-indigo-400">
          Send
        </button>
      </div>
      <p className="mt-1.5 px-1 text-[9.5px] leading-relaxed text-slate-500">
        Estimates for demo only. Not a legal determination — confirm before
        submitting.
      </p>
    </div>
  );
}
