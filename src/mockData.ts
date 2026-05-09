import type {
  AgentBrief,
  ChatMessage,
  KernelSession,
  RunResult,
  TraceEvent,
} from "./types";

export const mockChat: ChatMessage[] = [
  {
    id: "m1",
    role: "user",
    content:
      "I just got laid off in Oakland. Two kids, my partner makes about $1,800 a month. Rent is $2,400. What can I apply for?",
    ts: "2026-05-09T15:21:04Z",
  },
  {
    id: "m2",
    role: "assistant",
    content:
      "Based on what you shared you're likely eligible for CalFresh (SNAP) and may also qualify for Medi-Cal. Want me to start the CalFresh application? I'll stop before final submit so you can review.",
    ts: "2026-05-09T15:21:18Z",
  },
  {
    id: "m3",
    role: "user",
    content: "Yes, start with CalFresh.",
    ts: "2026-05-09T15:21:42Z",
  },
];

export const mockBriefMediCal: AgentBrief = {
  brief_id: "brf_01HXY2MEDI",
  goal_url: "https://benefitscal.com/apply",
  program: {
    program_id: "medi-cal",
    display_name: "Medi-Cal",
    agency: "CA Dept. of Health Care Services",
    likely_eligible: true,
    confidence: 0.76,
    rationale:
      "Household income ~$1,800/mo is at or below 138% FPL for a family of 4 in CA — automatic Medicaid expansion eligibility.",
  },
  hard_constraints: [
    "Stop at the review/confirmation screen — do not click final submit.",
    "Pause if asked to select a managed care plan — require user choice.",
  ],
  field_mapping: {
    "household.state": "CA",
    "household.size": 4,
    "household.monthly_income_usd": 1800,
    "coverage.type": "Medi-Cal",
    "applicant.ssn": "[REDACTED]",
    "applicant.dob": "[REDACTED]",
  },
  escalation_rules: [
    "If portal asks about immigration status → pause and ask user.",
    "If prior coverage history is required → ask user.",
  ],
};

export const mockBrief: AgentBrief = {
  brief_id: "brf_01HXY2AC8K",
  goal_url: "https://www.getcalfresh.org/apply",
  program: {
    program_id: "calfresh",
    display_name: "CalFresh (SNAP)",
    agency: "California Dept. of Social Services",
    likely_eligible: true,
    confidence: 0.82,
    rationale:
      "Household of 4 with combined gross income ~$1,800/mo is below the 200% FPL gross-income test for CA.",
  },
  hard_constraints: [
    "Stop at the review/confirmation screen — do not click final submit.",
    "Never enter SSN unless user has confirmed the field in this session.",
    "Pause and ask if the portal requests a document we don't have.",
  ],
  field_mapping: {
    "household.state": "CA",
    "household.size": 4,
    "household.zip": "94607",
    "household.monthly_income_usd": 1800,
    "household.rent_usd": 2400,
    "applicant.has_dependents": true,
    "applicant.ssn": "[REDACTED]",
    "applicant.dob": "[REDACTED]",
  },
  escalation_rules: [
    "If asked for prior-month income → ask user.",
    "If asked to upload pay stub → ask user.",
    "If portal returns a hard error → stop and surface.",
  ],
};

export const mockBriefs: AgentBrief[] = [mockBrief, mockBriefMediCal];

export const mockSession: KernelSession = {
  session_id: "kbs_01HXY2B4QF",
  cdp_ws_url: "wss://browser.kernel.io/ws/kbs_01HXY2B4QF",
  /* Intentionally empty: fake kernel.live URLs iframe as an endless spinner. */
  live_view_url: "",
  replay_url: "https://browser.kernel.io/replay/kbs_01HXY2B4QF.mp4",
  stealth: true,
  timeout_seconds: 7200,
  started_at: "2026-05-09T15:21:55Z",
};

const t = (sec: number) =>
  new Date(Date.parse("2026-05-09T15:21:55Z") + sec * 1000).toISOString();

export const mockTrace: TraceEvent[] = [
  {
    event_id: "e01",
    step_id: 1,
    ts: t(2),
    kind: "action",
    goal: "Open CalFresh application landing page",
    action: "goto",
    target_ref: "https://www.getcalfresh.org/apply",
    duration_ms: 1840,
    triggers_fired: [],
  },
  {
    event_id: "e02",
    step_id: 2,
    ts: t(6),
    kind: "action",
    goal: "Begin application",
    action: "click",
    target_ref: "button:has-text('Apply now')",
    duration_ms: 412,
    triggers_fired: [],
  },
  {
    event_id: "e03",
    step_id: 3,
    ts: t(10),
    kind: "action",
    goal: "Enter ZIP code",
    action: "fill",
    target_ref: "input[name='zip']",
    duration_ms: 220,
    triggers_fired: [],
  },
  {
    event_id: "e04",
    step_id: 4,
    ts: t(14),
    kind: "action",
    goal: "Continue to household section",
    action: "click",
    target_ref: "button:has-text('Continue')",
    duration_ms: 380,
    triggers_fired: ["multi_match"],
  },
  {
    event_id: "e05",
    step_id: 4,
    ts: t(15),
    kind: "verification",
    trigger: "multi_match",
    before_screenshot_url: "/screens/04-before.png",
    after_screenshot_url: "/screens/04-after.png",
    verdict: "SUCCESS",
    evidence:
      "Page advanced to '/household'. The disambiguated 'Continue' was the primary footer button.",
    latency_ms: 612,
  },
  {
    event_id: "e06",
    step_id: 5,
    ts: t(22),
    kind: "action",
    goal: "Set household size",
    action: "fill",
    target_ref: "input[name='household_size']",
    duration_ms: 180,
    triggers_fired: [],
  },
  {
    event_id: "e07",
    step_id: 6,
    ts: t(28),
    kind: "action",
    goal: "Pick benefit start date",
    action: "click",
    target_ref: "canvas#date-picker",
    duration_ms: 510,
    triggers_fired: ["nav_mismatch"],
  },
  {
    event_id: "e08",
    step_id: 6,
    ts: t(29),
    kind: "verification",
    trigger: "nav_mismatch",
    before_screenshot_url: "/screens/07-before.png",
    after_screenshot_url: "/screens/07-after.png",
    verdict: "FAILED_SILENT",
    evidence:
      "BEFORE and AFTER are pixel-identical. Date picker is a <canvas> element; DOM click did not register.",
    latency_ms: 740,
  },
  {
    event_id: "e09",
    step_id: 6,
    ts: t(31),
    kind: "promotion",
    reason: "FAILED_SILENT on canvas date picker — escalating to vision grounding.",
    ground_coordinates: { x: 0.42, y: 0.61 },
    ground_reasoning:
      "Date '15' visible at coords (0.42, 0.61) within calendar grid; matches user's earliest available start date.",
    executed_via: "cdp_click",
  },
  {
    event_id: "e10",
    step_id: 7,
    ts: t(36),
    kind: "action",
    goal: "Enter monthly rent",
    action: "fill",
    target_ref: "input[name='rent']",
    duration_ms: 170,
    triggers_fired: [],
  },
  {
    event_id: "e11",
    step_id: 8,
    ts: t(41),
    kind: "action",
    goal: "Continue to review",
    action: "click",
    target_ref: "button:has-text('Review my application')",
    duration_ms: 295,
    triggers_fired: ["consequential"],
  },
  {
    event_id: "e12",
    step_id: 8,
    ts: t(42),
    kind: "verification",
    trigger: "consequential",
    before_screenshot_url: "/screens/11-before.png",
    after_screenshot_url: "/screens/11-after.png",
    verdict: "SUCCESS",
    evidence: "URL is /review and the page heading reads 'Review your application'.",
    latency_ms: 588,
  },
  {
    event_id: "e13",
    step_id: 9,
    ts: t(43),
    kind: "budget",
    counter_name: "max_steps",
    value: 9,
    exhausted: false,
  },
];

export const mockResult: RunResult = {
  run_id: "run_01HXY2C0Z7",
  brief_id: mockBrief.brief_id,
  session: mockSession,
  step_count: 9,
  stopped_because: "review_screen_reached",
  stopped_detail:
    "Reached the application review screen. Final submit blocked by hard constraint — awaiting human review.",
  fields_touched: [
    "household.state",
    "household.zip",
    "household.size",
    "household.monthly_income_usd",
    "household.rent_usd",
    "benefit.start_date",
  ],
  questions_for_user: [
    "Confirm rent amount of $2,400/mo (portal asked for a 12-month average).",
    "Portal asked for a recent pay stub — do you want to upload one now or skip?",
  ],
  trace: mockTrace,
};

/** Empty run before first API response — avoids showing ``mockTrace`` as if it were a real run. */
export const skeletonRunResult: RunResult = {
  run_id: "run_pending",
  brief_id: mockBrief.brief_id,
  session: {
    session_id: "—",
    cdp_ws_url: "",
    live_view_url: "",
    replay_url: "",
    stealth: false,
    timeout_seconds: 7200,
    started_at: "1970-01-01T00:00:00Z",
  },
  step_count: 0,
  stopped_because: "dry_run_preview",
  stopped_detail: "Waiting for the ClaimPilot API — event log fills after /api/run returns.",
  fields_touched: [],
  questions_for_user: [],
  trace: [],
};
