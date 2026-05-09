/**
 * Bridges the Vite app to ClaimPilot REST (`vite` proxies `/api` → claimpilot-api).
 */

import type { AgentBrief, RunResult } from "../types";

export interface RunEnvelope {
  brief: AgentBrief;
  run: RunResult;
}

export async function fetchRunEnvelope(body: {
  fixture: string;
  portal_url?: string | null;
  entry_url?: string | null;
  max_steps?: number;
  dry_run: boolean;
}): Promise<RunEnvelope> {
  /** Always send dry_run explicitly — backend defaults missing field to ``true``. */
  const payload = {
    fixture: body.fixture,
    dry_run: Boolean(body.dry_run),
    max_steps: body.max_steps ?? 60,
    portal_url: body.portal_url ?? null,
    entry_url: body.entry_url ?? null,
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
