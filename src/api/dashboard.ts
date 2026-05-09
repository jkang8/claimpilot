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
  const r = await fetch("/api/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const text = await r.text().catch(() => r.statusText);
    throw new Error(`run failed (${r.status}): ${text}`);
  }
  return (await r.json()) as RunEnvelope;
}
