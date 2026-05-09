/**
 * Explicit ClaimPilot browser-run workflow — single source for UI stepper + chat prompts.
 * Keep in sync with ``render_cua_user_text`` workflow list in ``brief.py``.
 */

import type { RunResult } from "./types";

/** High-level phases for copy and routing (not 1:1 with every ``stopped_because`` slug). */
export type RunWorkflowPhase =
  | "awaiting_api"
  | "brief_ready"
  | "browser_starting"
  | "browser_automating"
  | "two_factor_required"
  | "post_mfa_handoff"
  | "needs_operator_input"
  | "run_complete";

export type WorkflowStepId =
  | "sync"
  | "brief"
  | "browser"
  | "sign_in_mfa"
  | "intake"
  | "stop_before_submit";

export type WorkflowStepStatus = "pending" | "current" | "done";

export interface WorkflowStepDef {
  id: WorkflowStepId;
  title: string;
  blurb: string;
}

/** Canonical order shown in Intake; wording aligns with CUA brief + product rules. */
export const WORKFLOW_STEPS: readonly WorkflowStepDef[] = [
  {
    id: "sync",
    title: "Load brief",
    blurb: "Fetch fixture + AgentBrief from the ClaimPilot API.",
  },
  {
    id: "brief",
    title: "Confirm goal",
    blurb: "Review program, goal URL, and hard constraints before running the browser.",
  },
  {
    id: "browser",
    title: "Open browser session",
    blurb: "Kernel or Lightcone session + live view; automation loop starts.",
  },
  {
    id: "sign_in_mfa",
    title: "Sign in & 2FA",
    blurb: "Portal login; pause for SMS/email/app codes from you when the portal asks.",
  },
  {
    id: "intake",
    title: "Portal intake",
    blurb: "Fill mapped fields; pause on unknowns per brief policy.",
  },
  {
    id: "stop_before_submit",
    title: "Stop at review",
    blurb: "Never final-submit; recap and hand off to a human.",
  },
] as const;

const MFA_HINTS =
  /\b(2fa|2-factor|mfa|multi[- ]factor|otp|one[- ]time|verification code|security code|authenticator|sms code|text code|email code|enter code)\b/i;

export function questionsSuggestMfa(questions: string[]): boolean {
  const blob = questions.join(" ");
  return MFA_HINTS.test(blob);
}

export function deriveWorkflowPhase(
  run: RunResult,
  ctx: { dryRun: boolean; runLoading: boolean; bootstrapLoading: boolean },
): RunWorkflowPhase {
  if (ctx.bootstrapLoading) return "awaiting_api";
  if (ctx.runLoading && !ctx.dryRun) return "browser_starting";
  /** Dry ``/api/run`` refetch — stay on goal/brief row while the envelope reloads. */
  if (ctx.runLoading && ctx.dryRun) return "brief_ready";

  const stopped = run.stopped_because;

  /** Same Kernel browser session after intake MFA submit — must not start a new run from chat. */
  if (stopped === "post_mfa_continue") return "post_mfa_handoff";

  if (questionsSuggestMfa(run.questions_for_user) && run.questions_for_user.length > 0) {
    return "two_factor_required";
  }
  if (stopped === "streaming_live") return "browser_automating";

  if (stopped === "dry_run_preview") return "brief_ready";

  if (run.questions_for_user.length > 0) return "needs_operator_input";

  if (stopped === "simulated_browser") return "browser_automating";

  return "run_complete";
}

/** Which workflow row is active; earlier rows are ``done``, later ``pending``. */
function workflowCurrentRow(phase: RunWorkflowPhase): number {
  const row: Record<RunWorkflowPhase, number> = {
    awaiting_api: 0,
    brief_ready: 1,
    browser_starting: 2,
    two_factor_required: 3,
    post_mfa_handoff: 4,
    browser_automating: 4,
    needs_operator_input: 4,
    run_complete: 5,
  };
  return row[phase];
}

export function workflowStepStatuses(
  run: RunResult,
  ctx: { dryRun: boolean; runLoading: boolean; bootstrapLoading: boolean },
): WorkflowStepStatus[] {
  const n = WORKFLOW_STEPS.length;
  if (ctx.bootstrapLoading) {
    return Array.from({ length: n }, (_, i) => (i === 0 ? "current" : "pending"));
  }
  const phase = deriveWorkflowPhase(run, ctx);
  if (phase === "run_complete") {
    return Array.from({ length: n }, () => "done");
  }
  const cur = workflowCurrentRow(phase);
  return WORKFLOW_STEPS.map((_, i) => {
    if (i < cur) return "done";
    if (i === cur) return "current";
    return "pending";
  });
}

export function mfaChatPrompt(questions: string[]): string {
  const tail = questions.length
    ? `\n\nPortal said:\n${questions.map((q) => `• ${q}`).join("\n")}`
    : "";
  return (
    "The browser run needs two-factor authentication (or a verification code) from you." +
    tail +
    "\n\nWhen ClaimPilot detected a BenefitsCal email code screen, paste the 6-digit code in the chat below — " +
    "it will be typed into the live Kernel session only (avoid pasting secrets into public logs elsewhere).\n\n" +
    "Otherwise you can type the code directly in the live view."
  );
}

export function operatorInputChatPrompt(questions: string[]): string {
  const body = questions.map((q) => `• ${q}`).join("\n");
  return (
    "The run paused and needs something from you before it can continue.\n\n" +
    body +
    "\n\nReply below with the missing detail, or use the live view to complete the step with a human in the loop."
  );
}
