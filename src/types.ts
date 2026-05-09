// Mirrors the typed contracts described in CLAUDE.md and the trace event
// schema from the hybrid_browser_agent reference. Keep these stable during
// a sprint — mock UI and real backend should agree on shapes.

export type Verdict =
  | "SUCCESS"
  | "FAILED_VISIBLE"
  | "FAILED_SILENT"
  | "AMBIGUOUS";

export type TriggerReason =
  | "consequential" // submit/save/confirm/etc
  | "multi_match" // locator resolved >1 element
  | "nav_mismatch"; // expected_navigation didn't fire

// ──────────────────────────────────────────────────────────────────────
// Intake → AgentBrief
// ──────────────────────────────────────────────────────────────────────

export interface HouseholdIntake {
  state: string;
  household_size: number;
  monthly_income_usd: number;
  rent_usd?: number;
  has_dependents: boolean;
  notes?: string;
}

export interface ProgramMatch {
  program_id: string;
  display_name: string;
  agency: string;
  likely_eligible: boolean;
  confidence: number; // 0..1
  rationale: string;
}

export interface AgentBrief {
  brief_id: string;
  goal_url: string;
  program: ProgramMatch;
  hard_constraints: string[]; // e.g. "stop at review screen"
  field_mapping: Record<string, string | number | boolean>;
  escalation_rules: string[];
}

// ──────────────────────────────────────────────────────────────────────
// Kernel session metadata
// ──────────────────────────────────────────────────────────────────────

export interface KernelSession {
  session_id: string;
  cdp_ws_url: string;
  live_view_url: string;
  replay_url?: string;
  stealth: boolean;
  timeout_seconds: number;
  started_at: string; // ISO
}

// ──────────────────────────────────────────────────────────────────────
// Trace events (typed, append-only)
// ──────────────────────────────────────────────────────────────────────

interface TraceEventBase {
  event_id: string;
  step_id: number;
  ts: string; // ISO
}

export interface ActionAttempt extends TraceEventBase {
  kind: "action";
  goal: string;
  action: string; // e.g. 'click', 'fill', 'goto'
  target_ref: string; // human-readable selector / locator
  duration_ms: number;
  triggers_fired: TriggerReason[];
}

export interface VerificationCall extends TraceEventBase {
  kind: "verification";
  trigger: TriggerReason;
  before_screenshot_url: string;
  after_screenshot_url: string;
  verdict: Verdict;
  evidence: string;
  latency_ms: number;
}

export interface PromotionEvent extends TraceEventBase {
  kind: "promotion";
  reason: string; // why we promoted
  ground_coordinates: { x: number; y: number };
  ground_reasoning: string;
  executed_via: "cdp_click" | "cdp_type";
}

export interface BudgetEvent extends TraceEventBase {
  kind: "budget";
  counter_name:
    | "max_steps"
    | "max_promotions"
    | "max_consecutive_promotions"
    | "max_verifier_calls";
  value: number;
  exhausted: boolean;
}

export type TraceEvent =
  | ActionAttempt
  | VerificationCall
  | PromotionEvent
  | BudgetEvent;

// ──────────────────────────────────────────────────────────────────────
// RunResult — the audit-record consumed by summary UI
// ──────────────────────────────────────────────────────────────────────

export type StoppedReason =
  | "review_screen_reached"
  | "constraint_block"
  | "budget_exhausted"
  | "needs_user_input"
  | "post_mfa_continue"
  | "user_canceled"
  | "error"
  | "dry_run_preview"
  | "simulated_browser"
  | "streaming_live";

export interface RunResult {
  run_id: string;
  brief_id: string;
  session: KernelSession;
  step_count: number;
  stopped_because: StoppedReason;
  stopped_detail: string;
  fields_touched: string[];
  questions_for_user: string[];
  trace: TraceEvent[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  ts: string;
}
