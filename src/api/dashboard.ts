/**
 * Bridges the Vite app to ClaimPilot REST (`vite` proxies `/api` → claimpilot-api).
 */

import type { AgentBrief, KernelSession, RunResult, TraceEvent } from "../types";

export interface RunEnvelope {
  brief: AgentBrief;
  run: RunResult;
}

/** One NDJSON object from POST ``/api/run/stream``. */
type StreamRow =
  | { phase: "start"; brief: AgentBrief; run: RunResult }
  | { phase: "session"; session: KernelSession }
  | { phase: "trace"; event: TraceEvent }
  | { phase: "final"; brief: AgentBrief; run: RunResult }
  | { phase: "error"; detail: string };

function mergeTrace(prev: RunResult, evt: TraceEvent): RunResult {
  const trace = [...prev.trace, evt];
  const sid = typeof evt.step_id === "number" ? evt.step_id : prev.step_count;
  return {
    ...prev,
    trace,
    step_count: Math.max(prev.step_count, sid),
  };
}

export async function postSessionMfa(sessionId: string, code: string): Promise<{
  ok: boolean;
  detail?: string;
  step?: string;
}> {
  const r = await fetch("/api/session/mfa", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, code }),
  });
  const text = await r.text().catch(() => r.statusText);
  if (!r.ok) {
    let detail = text;
    try {
      const j = JSON.parse(text) as { detail?: unknown };
      if (typeof j.detail === "string") detail = j.detail;
      else if (Array.isArray(j.detail) && j.detail.length > 0) {
        const first = j.detail[0] as { msg?: string };
        if (typeof first?.msg === "string") detail = first.msg;
      }
    } catch {
      /* keep raw */
    }
    throw new Error(detail || `mfa failed (${r.status})`);
  }
  return JSON.parse(text) as { ok: boolean; detail?: string; step?: string };
}

export async function fetchRunEnvelope(body: {
  fixture: string;
  portal_url?: string | null;
  entry_url?: string | null;
  max_steps?: number;
  dry_run: boolean;
  user_answers?: Record<string, string>;
  resume_kernel_session_id?: string | null;
}): Promise<RunEnvelope> {
  /** Always send dry_run explicitly — backend defaults missing field to ``true``. */
  const payload = {
    fixture: body.fixture,
    dry_run: Boolean(body.dry_run),
    max_steps: body.max_steps ?? 60,
    portal_url: body.portal_url ?? null,
    entry_url: body.entry_url ?? null,
    user_answers: body.user_answers ?? null,
    resume_kernel_session_id: body.resume_kernel_session_id ?? null,
  };
  const r = await fetch("/api/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) {
    const text = await r.text().catch(() => r.statusText);
    throw new Error(`run failed (${r.status}): ${text}`);
  }
  return (await r.json()) as RunEnvelope;
}

export async function streamRunEnvelope(
  body: {
    fixture: string;
    portal_url?: string | null;
    entry_url?: string | null;
    max_steps?: number;
    dry_run: boolean;
    user_answers?: Record<string, string>;
    resume_kernel_session_id?: string | null;
  },
  opts?: {
    signal?: AbortSignal;
    onStart?: (env: RunEnvelope) => void;
    onSession?: (env: RunEnvelope) => void;
    onTrace?: (env: RunEnvelope) => void;
  },
): Promise<RunEnvelope> {
  const payload = {
    fixture: body.fixture,
    dry_run: Boolean(body.dry_run),
    max_steps: body.max_steps ?? 60,
    portal_url: body.portal_url ?? null,
    entry_url: body.entry_url ?? null,
    user_answers: body.user_answers ?? null,
    resume_kernel_session_id: body.resume_kernel_session_id ?? null,
  };

  const r = await fetch("/api/run/stream", {
    method: "POST",
    headers: {
      Accept: "application/x-ndjson, application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    signal: opts?.signal,
  });

  if (!r.ok || !r.body) {
    const text = await r.text().catch(() => r.statusText);
    throw new Error(`run stream failed (${r.status}): ${text}`);
  }

  let live: RunEnvelope | null = null;
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = "";

  const ingestRow = (row: StreamRow): RunEnvelope | null => {
    switch (row.phase) {
      case "error":
        throw new Error(row.detail || "run stream error");
      case "start": {
        const env: RunEnvelope = { brief: row.brief, run: row.run };
        live = env;
        opts?.onStart?.(env);
        return null;
      }
      case "session": {
        if (!live) throw new Error("session row before stream start");
        const env: RunEnvelope = {
          brief: live.brief,
          run: { ...live.run, session: row.session },
        };
        live = env;
        opts?.onSession?.(env);
        return null;
      }
      case "trace": {
        if (!live) throw new Error("trace row before stream start");
        const env: RunEnvelope = {
          brief: live.brief,
          run: mergeTrace(live.run, row.event),
        };
        live = env;
        opts?.onTrace?.(env);
        return null;
      }
      case "final":
        return { brief: row.brief, run: row.run };
    }
  };

  const drainLineBuffer = (): RunEnvelope | null => {
    let nl = buf.indexOf("\n");
    while (nl !== -1) {
      const line = buf.slice(0, nl).trim();
      buf = buf.slice(nl + 1);
      nl = buf.indexOf("\n");
      if (!line) continue;
      const row = JSON.parse(line) as StreamRow;
      const fin = ingestRow(row);
      if (fin) return fin;
    }
    return null;
  };

  while (true) {
    const { done, value } = await reader.read();
    buf += dec.decode(value ?? new Uint8Array(), { stream: !done });
    const finEarly = drainLineBuffer();
    if (finEarly) return finEarly;
    if (done) break;
  }

  const tail = buf.trim();
  if (tail) {
    const fin = ingestRow(JSON.parse(tail) as StreamRow);
    if (fin) return fin;
  }

  throw new Error("run stream ended without final envelope");
}
