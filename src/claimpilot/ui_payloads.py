"""Maps core Pydantic contracts to the React app's JSON shapes (src/types.ts)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, Literal

from claimpilot.contracts import AgentBrief, PersonaFixture, RunResult
from claimpilot.trace_build import describe_cua_action

UiStoppedReason = Literal[
    "review_screen_reached",
    "constraint_block",
    "budget_exhausted",
    "needs_user_input",
    "user_canceled",
    "error",
    "dry_run_preview",
    "simulated_browser",
    "streaming_live",
]


def normalize_stopped(rr: RunResult) -> UiStoppedReason:
    s = rr.stopped_because
    if s == "mfa_email_code_required":
        return "needs_user_input"
    if s == "run_streaming":
        return "streaming_live"
    if s == "dry_run_preview":
        return "dry_run_preview"
    if s == "simulated_demo":
        return "simulated_browser"
    if s.startswith(("submit_gate_blocked", "blocked_entry_url_frag")):
        return "constraint_block"
    if s == "max_steps":
        return "budget_exhausted"
    if s in ("kernel_import_error",):
        return "error"
    if s.startswith("fatal:") or s in ("unsupported_action", "action_execution_error"):
        return "error"
    if s in ("model_terminate", "model_answer", "model_done"):
        return "review_screen_reached"
    if s == "no_computer_call":
        return "needs_user_input"
    return "needs_user_input"


def stopped_detail(rr: RunResult) -> str:
    if rr.stopped_because == "run_streaming":
        return (
            "Live run started — trace updates stream in as browser steps complete "
            "(long waits on Northstar have no intermediate rows)."
        )
    if rr.stopped_because == "mfa_email_code_required":
        return (
            "BenefitsCal email verification (MFA) detected. "
            "Paste the 6-digit code from your email into the intake chat to submit it in the live browser."
        )
    if rr.stopped_because == "dry_run_preview":
        return (
            "The API returned brief + mock run shape only. "
            "Uncheck “dry run” and click Run browser to start Lightcone (uses API credits)."
        )
    if rr.stopped_because == "simulated_demo":
        return (
            "Offline simulated browser (CLAIMPILOT_SIMULATE_BROWSER). "
            "The live view iframe loads a placeholder page served by ClaimPilot API. "
            "Set TZAFON_API_KEY to run Lightcone/KERNEL for real computer-use loops."
        )
    if rr.questions_for_user:
        base = " ".join(rr.questions_for_user[:2])[:800]
    else:
        base = rr.stopped_because
    if rr.stopped_because == "max_steps":
        base = (
            f"{base} You can raise max_steps "
            "(API default 60, up to 200) if the portal still needs more interactions."
        )
    return base[:900]


def _pick_from_endpoints(ep: dict[str, str], *keys: str) -> str:
    for k in keys:
        v = ep.get(k)
        if v:
            return v
    for k, v in ep.items():
        if not isinstance(v, str) or not v:
            continue
        lk = k.lower()
        if "live" in lk or lk.endswith("_stream"):
            return v
    return ""


def kernel_session_payload(
    *,
    session_id: str,
    endpoints: dict[str, str] | None,
    stealth: bool = False,
    timeout_seconds: int = 7200,
) -> dict[str, Any]:
    ep = dict(endpoints or {})
    live = _pick_from_endpoints(
        ep,
        "live_view_url",
        "live_view",
        "live",
        "stream_url",
        "browser_live_view_url",
        "browser_stream_url",
        "stream",
        "view_url",
    )
    if not live:
        for v in ep.values():
            if not isinstance(v, str) or not v.startswith("http"):
                continue
            low = v.lower()
            if "live" in low or "stream" in low or "view" in low:
                live = v
                break
    if not live:
        for v in ep.values():
            if isinstance(v, str) and v.startswith("http"):
                live = v
                break
    cdp = (
        ep.get("cdp_ws_url")
        or ep.get("cdp_url")
        or ep.get("cdp")
        or ep.get("websocket_url")
        or ""
    )
    if not cdp:
        cdp = f"wss://lightcone.local/computer/{session_id}"
    replay = ep.get("replay_url") or ep.get("recording_url") or ""

    started = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    return {
        "session_id": session_id,
        "cdp_ws_url": cdp,
        "live_view_url": live,
        "replay_url": replay if replay else f"about:blank#replay-{session_id}",
        "stealth": stealth,
        "timeout_seconds": timeout_seconds,
        "started_at": started,
    }


def persona_program_stub(persona: PersonaFixture) -> dict[str, Any]:
    prog = (persona.programs_of_interest[0] if persona.programs_of_interest else "benefits").lower()
    hub: dict[str, tuple[str, str]] = {
        "snap": ("SNAP / CalFresh pathway", "State agency (demo labeling)"),
        "calfresh": ("CalFresh (SNAP)", "California Dept. of Social Services"),
        "medicaid": ("Medicaid", "State Medicaid authority"),
        "medicare": ("Medicare counseling", "CMS / broker (demo labeling)"),
    }
    disp, agency = hub.get(prog, (prog.title() + " (benefits)", "Agency varies by jurisdiction"))
    members = len(persona.household_members)
    cash = persona.estimated_monthly_income_usd
    rationale = (
        f"Fixture {persona.id}: {members} household member(s) in {persona.state}. "
        "Eligibility is illustrative only for this demo."
    )
    if cash is not None:
        rationale += f" Declared monthly income ~${int(cash):,}."
    return {
        "program_id": prog.replace(" ", "_"),
        "display_name": disp,
        "agency": agency,
        "likely_eligible": True,
        "confidence": 0.75,
        "rationale": rationale,
    }


def agent_brief_ui(
    *,
    brief: AgentBrief,
    persona: PersonaFixture,
    brief_id: str,
    goal_url: str,
) -> dict[str, Any]:
    fm: dict[str, Any] = {}
    for k, v in brief.field_mapping.items():
        try:
            fm[k] = int(v, 10)
        except ValueError:
            try:
                f = float(v)
                fm[k] = int(f) if f == int(f) else f
            except ValueError:
                fm[k] = v

    escalation = [
        f"unknown_field_policy={brief.unknown_field_policy!r} — pause instead of inventing data.",
    ]
    for frag in brief.blocked_url_fragments:
        escalation.append(f"Blocked URL fragment guard: {frag!r}")

    return {
        "brief_id": brief_id,
        "goal_url": goal_url,
        "program": persona_program_stub(persona),
        "hard_constraints": list(brief.hard_constraints),
        "field_mapping": fm,
        "escalation_rules": escalation,
    }


def trace_from_step_events(
    step_events: list[str],
    *,
    base: datetime | None = None,
) -> list[dict[str, Any]]:
    """Synthesize minimal action-only trace rows for the UI from CUA step logs."""

    base = base or datetime.now(UTC)
    out: list[dict[str, Any]] = []
    for i, ev in enumerate(step_events):
        step_id = 0
        action = "unknown"
        if ":" in ev:
            head, _, tail = ev.partition(":")
            try:
                step_id = int(head)
            except ValueError:
                step_id = i + 1
            action = tail or "unknown"
        else:
            step_id = i + 1
            action = ev
        goal, target_ref = describe_cua_action(SimpleNamespace(type=action))
        ts = base.timestamp() + i * 0.25
        dt = datetime.fromtimestamp(ts, tz=UTC).replace(microsecond=0)
        iso = dt.isoformat().replace("+00:00", "Z")
        out.append(
            {
                "event_id": f"evt_{uuid.uuid4().hex[:10]}",
                "step_id": step_id,
                "ts": iso,
                "kind": "action",
                "goal": goal,
                "action": action,
                "target_ref": target_ref[:500],
                "duration_ms": 1,
                "triggers_fired": [],
            }
        )
    return out


def run_result_ui(
    *,
    rr: RunResult,
    brief_id: str,
    run_id: str,
    session_timeout_seconds: int = 7200,
) -> dict[str, Any]:
    sid = rr.session_id or f"dry_{uuid.uuid4().hex[:12]}"
    ks = kernel_session_payload(
        session_id=sid,
        endpoints=rr.session_endpoints,
        timeout_seconds=session_timeout_seconds,
    )
    if rr.trace_events:
        trace = list(rr.trace_events)
    else:
        trace = trace_from_step_events(rr.step_events, base=datetime.now(UTC))

    return {
        "run_id": run_id,
        "brief_id": brief_id,
        "session": ks,
        "step_count": rr.step_count,
        "stopped_because": normalize_stopped(rr),
        "stopped_detail": stopped_detail(rr),
        "fields_touched": list(rr.fields_touched.keys()),
        "questions_for_user": list(rr.questions_for_user),
        "trace": trace,
    }


def run_stream_placeholder_ui(
    *,
    brief_id: str,
    run_id: str,
) -> dict[str, Any]:
    rr = RunResult(
        step_count=0,
        stopped_because="run_streaming",
        fields_touched={},
        questions_for_user=[],
        session_id=None,
        session_endpoints=None,
        step_events=[],
        trace_events=[],
    )
    return run_result_ui(rr=rr, brief_id=brief_id, run_id=run_id)


def dry_run_placeholder(
    *,
    brief_id: str,
    run_id: str,
) -> dict[str, Any]:
    rr = RunResult(
        step_count=0,
        stopped_because="dry_run_preview",
        fields_touched={},
        questions_for_user=[],
        session_id=None,
        session_endpoints=None,
        step_events=[],
    )
    # goal override for session display
    ui = run_result_ui(rr=rr, brief_id=brief_id, run_id=run_id)
    ui["session"]["session_id"] = "dry_run"
    ui["session"]["live_view_url"] = ""
    ui["session"]["cdp_ws_url"] = "wss://dry-run.local/disconnected"
    return ui
