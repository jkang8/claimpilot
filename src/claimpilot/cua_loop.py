"""Lightcone cloud browser + Responses API computer-use loop (Northstar executor)."""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, Protocol

from tzafon import ComputerSession, Lightcone

from claimpilot.brief import render_cua_user_text
from claimpilot.contracts import AgentBrief, RunResult
from claimpilot.safety import normalize_fragments, url_matches_blocked_fragments
from claimpilot.trace_build import (
    TraceTimeline,
    describe_cua_action,
    max_trace_step_id,
    trace_action_row,
    trace_budget_row,
)

log = logging.getLogger(__name__)

Viewport = tuple[int, int]
DISPLAY_WIDTH = 1280
DISPLAY_HEIGHT = 720


class BrowserCuaPort(Protocol):
    """Browser backend for Northstar responses + computer_call execution (hosted or Kernel)."""

    @property
    def session_id(self) -> str | None: ...

    def prepare_display(self, width: int, height: int) -> None:
        """Resize / sync viewport; refresh session endpoint metadata where applicable."""

    def session_endpoints_snapshot(self) -> dict[str, str]:
        ...

    def navigate(self, url: str) -> None: ...

    def screenshot_image_url_for_model(self) -> str:
        """HTTPS screenshot URL or data URL accepted by Responses ``input_image``."""

    def pause_after_step(self, seconds: float) -> None: ...

    def execute_model_action(self, action: object) -> str | None:
        """Run one ``computer_call`` action; terminal actions return stopped_because slug."""


class LightconeBrowserPort:
    __slots__ = ("_computer", "_endpoints")

    def __init__(self, computer: ComputerSession) -> None:
        self._computer = computer
        self._endpoints: dict[str, str] = {}

    @property
    def session_id(self) -> str | None:
        return self._computer.id

    def prepare_display(self, width: int, height: int) -> None:
        self._computer.set_viewport(width, height, scale_factor=1.0)
        self._endpoints = dict(self._computer.retrieve().endpoints or {})

    def session_endpoints_snapshot(self) -> dict[str, str]:
        return dict(self._endpoints)

    def navigate(self, url: str) -> None:
        self._computer.navigate(url)

    def screenshot_image_url_for_model(self) -> str:
        screenshot = self._computer.screenshot()
        url = ComputerSession.get_screenshot_url(screenshot)
        if not url:
            raise RuntimeError("Lightcone screenshot returned no image URL")
        return url

    def pause_after_step(self, seconds: float) -> None:
        self._computer.wait(seconds)

    def execute_model_action(self, action: object) -> str | None:
        return execute_computer_action(self._computer, action)


TraceSink = Callable[[dict[str, Any]], None] | None
SessionSink = Callable[[str | None, dict[str, str]], None] | None


def _redact_typed_text_for_run_result(
    raw: str,
    *,
    login_user: str | None,
    login_pass: str | None,
) -> str:
    """Strip portal test secrets from persisted ``fields_touched`` excerpts."""

    s = raw
    lu = (login_user or "").strip()
    lp = (login_pass or "").strip()
    if lp and s.strip() == lp:
        return "[password redacted]"
    if lu and s.strip() == lu:
        return "[username redacted]"
    if lp and lp in s:
        s = s.replace(lp, "[redacted]")
    if lu and lu in s:
        s = s.replace(lu, "[redacted]")
    return s[:80] + "…" if len(s) > 80 else s


def _try_kernel_benefitscal_terms_gate(port: object, emit: Callable[[str], None]) -> None:
    """Kernel-only: best-effort BenefitsCal **Use Terms** / **I ACCEPT**.

    No-ops when the interstitial is absent (e.g. straight to dashboard). Never raises;
    a failed click after detection is treated as skipped so the CUA loop always continues.
    """

    fn = getattr(port, "try_accept_benefitscal_terms", None)
    if not callable(fn):
        return
    out = fn()
    if not isinstance(out, dict):
        return
    if out.get("accepted"):
        emit("terms: BenefitsCal 'I ACCEPT' clicked (Use Terms gate)")
        return
    if out.get("ok") and out.get("skipped"):
        return
    if not out.get("ok"):
        err = str(out.get("err", ""))[:220]
        if err:
            emit(f"terms: BenefitsCal accept attempt failed: {err}")


def _try_kernel_benefitscal_apply_interstitial_gate(port: object, emit: Callable[[str], None]) -> None:
    """Kernel-only: BenefitsCal apply overview **BEGIN** + Helpful Tips bottom **Next**."""

    fn = getattr(port, "try_apply_flow_interstitial", None)
    if not callable(fn):
        return
    out = fn()
    if not isinstance(out, dict):
        return
    if not out.get("ok"):
        err = str(out.get("err", ""))[:220]
        if err:
            emit(f"apply_flow: Playwright gate error: {err}")
        return
    for row in out.get("actions") or []:
        if not isinstance(row, dict):
            continue
        via = str(row.get("via") or "")
        err = str(row.get("err") or "").strip()
        if via == "overview_begin":
            emit(
                "apply_flow: BenefitsCal BEGIN clicked (Application Process Overview)"
                + (f" — {err[:180]}" if err else "")
            )
        elif via == "helpful_next":
            emit(
                "apply_flow: BenefitsCal bottom Next clicked (Helpful Tips)"
                + (f" — {err[:180]}" if err else "")
            )
        elif err:
            emit(f"apply_flow: {via!r} — {err[:180]}")


def _try_kernel_benefitscal_dashboard_gate(port: object, emit: Callable[[str], None]) -> None:
    """Kernel-only: from the post-login dashboard, drive into the Apply for Benefits flow.

    Tries **CONTINUE** on an in-progress ``Finish Your Application`` card, then the
    ``Start a new application`` link on ``Apply for Benefits``, then a direct
    ``page.goto(/ApplyForBenefits/ABHLT)``. No-ops when not on the dashboard.
    Never raises so the CUA loop always continues and Northstar can take over.
    """

    fn = getattr(port, "try_apply_for_benefits_from_dashboard", None)
    if not callable(fn):
        return
    out = fn()
    if not isinstance(out, dict):
        return
    via = str(out.get("via") or "")
    final_url = str(out.get("final_url") or "")[:200]
    if via == "goto_rejected_back_to_dashboard":
        emit(
            "dashboard: BenefitsCal /ApplyForBenefits deep link returned to Dashboard "
            "(portal expects todo-card entry). Further ABHLT gotos skipped this session; "
            f"use CONTINUE or Start a new application — {final_url}"
        )
        return
    if via == "skip_goto_still_on_dashboard":
        emit(
            "dashboard: BenefitsCal on Dashboard (ABHLT goto disabled after bounce); "
            "retrying card clicks only"
        )
        return
    if out.get("navigated"):
        if via == "already_in_apply":
            emit(f"dashboard: BenefitsCal already in apply flow ({final_url})")
        elif via == "goto_fallback":
            emit(
                "dashboard: BenefitsCal click did not navigate — forced goto into "
                f"Apply for Benefits flow ({final_url})"
            )
        elif via == "goto_fallback_other":
            emit(f"dashboard: BenefitsCal goto left Dashboard ({final_url})")
        elif via == "already_off_dashboard_apply":
            emit(f"dashboard: BenefitsCal already off Dashboard / in apply ({final_url})")
        elif via == "continue_apply":
            emit(
                "dashboard: BenefitsCal CONTINUE (Finish Your Application) navigated "
                f"into apply flow ({final_url})"
            )
        else:
            emit(
                "dashboard: BenefitsCal 'Start a new application' click navigated "
                f"into Apply for Benefits flow ({final_url})"
            )
        return
    if out.get("ok") and out.get("skipped"):
        return
    if not out.get("ok"):
        err = str(out.get("err", ""))[:220]
        if err:
            emit(f"dashboard: BenefitsCal apply attempt failed: {err}")


def _kernel_benefitscal_mfa_probe(
    port: object,
    emit: Callable[[str], None],
    *,
    poll_for_seconds: float = 0.0,
    poll_interval_seconds: float = 0.2,
) -> bool:
    """True when the Kernel Playwright hook sees BenefitsCal email MFA (``#securityQ``).

    With ``poll_for_seconds`` > 0, retries until the SPA finishes painting — otherwise a
    single probe can miss MFA and the loop falls through to the first Northstar call, which
    often sits tens of seconds in ``responses.create``.
    """

    mfa_dom = getattr(port, "detect_benefitscal_email_mfa", None)
    if not callable(mfa_dom):
        return False
    deadline = time.monotonic() + max(0.0, poll_for_seconds)
    announced = False
    while True:
        if mfa_dom():
            return True
        if time.monotonic() >= deadline:
            return False
        if poll_for_seconds <= 0:
            return False
        if not announced:
            emit(
                "mfa: waiting briefly for BenefitsCal email verification screen to render "
                f"(up to {poll_for_seconds:.0f}s before Northstar)…"
            )
            announced = True
        time.sleep(poll_interval_seconds)


def _run_browser_cua_iteration(
    client: Lightcone,
    *,
    brief: AgentBrief,
    port: BrowserCuaPort,
    viewport: Viewport,
    max_steps: int,
    model: str,
    entry_url_override: str | None,
    emit: Callable[[str], None],
    trace_sink: TraceSink = None,
    session_sink: SessionSink = None,
    portal_login_username: str | None = None,
    portal_login_password: str | None = None,
    playwright_seed_login: bool = True,
    skip_entry_navigation: bool = False,
) -> RunResult:
    vw, vh = viewport
    blocked = normalize_fragments(brief.blocked_url_fragments)
    plu = (portal_login_username or "").strip()
    plp = (portal_login_password or "").strip()
    if plu and plp:
        emit("portal sign-in: TEST_USERNAME and TEST_PASSWORD are included in model instructions")

    environment = "browser"
    tools = [_tool_spec((vw, vh), environment=environment)]
    img_detail = _responses_input_image_detail()

    steps = 0
    step_log: list[str] = []
    touched: dict[str, str] = {}
    trace_events: list[dict[str, Any]] = []
    timeline = TraceTimeline()

    def emit_trace_live(row: dict[str, Any]) -> None:
        if trace_sink is not None:
            trace_sink(row)

    def finish(
        *,
        step_count: int,
        stopped_because: str,
        fields_touched: dict[str, str],
        questions_for_user: list[str],
        raw_log_path: str | None = None,
        sid: str | None = None,
        eps: dict[str, str] | None = None,
    ) -> RunResult:
        endpoints = eps if eps is not None else port.session_endpoints_snapshot()
        trace_out = list(trace_events)
        if trace_out or step_count > 0:
            exhausted = stopped_because == "max_steps"
            bud_id = step_count if step_count > 0 else max_trace_step_id(trace_out)
            if bud_id < 1 and trace_out:
                bud_id = max_trace_step_id(trace_out)
            bud = trace_budget_row(
                step_id=bud_id,
                ts_iso=timeline.peek_ts(),
                counter_name="max_steps",
                value=step_count,
                exhausted=exhausted,
            )
            trace_out.append(bud)
            emit_trace_live(bud)
            timeline.advance(0, gap_ms=40)
        return RunResult(
            step_count=step_count,
            stopped_because=stopped_because,
            fields_touched=fields_touched,
            questions_for_user=questions_for_user,
            raw_log_path=raw_log_path,
            session_id=sid if sid is not None else port.session_id,
            session_endpoints=(dict(endpoints) if endpoints else None),
            step_events=list(step_log),
            trace_events=trace_out,
        )

    try:
        port.prepare_display(vw, vh)
        if session_sink is not None:
            session_sink(port.session_id, dict(port.session_endpoints_snapshot()))

        entry_url: str | None = None
        trace_row_offset = 0
        if not skip_entry_navigation:
            if entry_url_override:
                entry_url = entry_url_override
            elif brief.goal_entry_url is not None:
                entry_url = str(brief.goal_entry_url)

            if entry_url:
                bad, matched = url_matches_blocked_fragments(entry_url, blocked)
                if bad:
                    return finish(
                        step_count=0,
                        stopped_because=f"blocked_entry_url_frag:{matched}",
                        fields_touched={},
                        questions_for_user=[
                            "Entry URL matches a submit-risk fragment — choose a safer landing URL."
                        ],
                        eps=port.session_endpoints_snapshot(),
                    )
                emit(f"navigate entry {entry_url!r}")
                tn0 = time.monotonic()
                port.navigate(entry_url)
                dur_nav = max(1, int((time.monotonic() - tn0) * 1000))
                nav_ts = timeline.peek_ts()
                nav_trace = trace_action_row(
                    step_id=1,
                    ts_iso=nav_ts,
                    goal="Navigate to briefing entry URL",
                    action="goto",
                    target_ref=entry_url,
                    duration_ms=dur_nav,
                    triggers_fired=[],
                )
                trace_events.append(nav_trace)
                emit_trace_live(nav_trace)
                timeline.advance(dur_nav)
                trace_row_offset = 1

        if skip_entry_navigation:
            emit("resume: skipping entry navigation — continuing from current portal page")

        login_prefilled = False
        playwright_portal_validation: list[str] = []
        if entry_url and plu and plp and playwright_seed_login:
            seeder = getattr(port, "try_playwright_seed_login", None)
            if callable(seeder):
                seed_out: dict[str, Any] | bool | None = seeder(
                    plu, plp, emit, enabled=playwright_seed_login
                )
                if isinstance(seed_out, dict):
                    login_prefilled = bool(seed_out.get("ok"))
                    playwright_portal_validation = [
                        str(x).strip()
                        for x in (seed_out.get("validation_messages") or [])
                        if str(x).strip()
                    ]
                else:
                    login_prefilled = bool(seed_out)
                touched["playwright_seed_login"] = "ok" if login_prefilled else "failed_or_skipped"
                seed_ts = timeline.peek_ts()
                seed_trace = trace_action_row(
                    step_id=trace_row_offset + 1,
                    ts_iso=seed_ts,
                    goal="Playwright DOM seed (username/password)",
                    action="playwright_fill",
                    target_ref=json.dumps(
                        {
                            "ok": login_prefilled,
                            "validation_messages": playwright_portal_validation[:8],
                        },
                        separators=(",", ":"),
                    ),
                    duration_ms=1,
                    triggers_fired=[],
                )
                trace_events.append(seed_trace)
                emit_trace_live(seed_trace)
                timeline.advance(1, gap_ms=40)
                trace_row_offset += 1

        seed_credentials_context = bool(entry_url and plu and plp and playwright_seed_login)
        mfa_poll_pre_model = 6.0 if seed_credentials_context else 0.0
        if _kernel_benefitscal_mfa_probe(
            port,
            emit,
            poll_for_seconds=mfa_poll_pre_model,
        ):
            emit("mfa: BenefitsCal email verification gate detected (DOM, pre-model)")
            mfa_trace = trace_action_row(
                step_id=trace_row_offset + 1,
                ts_iso=timeline.peek_ts(),
                goal="BenefitsCal email MFA — pause for operator code",
                action="mfa_pause",
                target_ref="input#securityQ",
                duration_ms=1,
                triggers_fired=[],
            )
            trace_events.append(mfa_trace)
            emit_trace_live(mfa_trace)
            timeline.advance(1, gap_ms=40)
            return finish(
                step_count=0,
                stopped_because="mfa_email_code_required",
                fields_touched=touched.copy(),
                questions_for_user=[
                    "BenefitsCal is asking for the 6-digit email verification code (MFA).",
                    "Paste the code in the ClaimPilot intake chat to submit it into this browser session.",
                ],
            )

        _try_kernel_benefitscal_terms_gate(port, emit)
        _try_kernel_benefitscal_dashboard_gate(port, emit)
        _try_kernel_benefitscal_apply_interstitial_gate(port, emit)

        instructions = render_cua_user_text(
            brief,
            portal_login_username=portal_login_username,
            portal_login_password=portal_login_password,
            login_prefilled_by_playwright=login_prefilled,
            playwright_portal_validation=playwright_portal_validation or None,
        )

        ts = time.monotonic()
        emit(
            "screenshot: capturing initial viewport for Northstar "
            "(Kernel/Lightcone can take a bit)…"
        )
        screenshot_url = port.screenshot_image_url_for_model()
        emit(f"screenshot: initial ready in {time.monotonic() - ts:.1f}s")

        tr = time.monotonic()
        emit("Northstar: first responses.create in flight (often 30–120s+)…")
        response = client.responses.create(
            model=model,
            input=[
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": instructions},
                        {"type": "input_image", "image_url": screenshot_url, "detail": img_detail},
                    ],
                },
            ],
            tools=tools,
        )
        emit(
            "Northstar: first response received in "
            f"{time.monotonic() - tr:.1f}s id={getattr(response, 'id', '?')}"
        )

        while steps < max_steps:
            computer_call = _find_computer_call(response)
            _log_assistant_messages(response)

            if computer_call is None:
                emit("no computer_call output — exiting loop cleanly")
                for line in _northstar_response_diagnostics(response):
                    log.warning("Northstar (no computer_call): %s", line)
                    emit(f"northstar_diag: {line}")
                return finish(
                    step_count=steps,
                    stopped_because="no_computer_call",
                    fields_touched=touched.copy(),
                    questions_for_user=no_computer_call_questions(response),
                )

            action = getattr(computer_call, "action", None)
            pending = getattr(computer_call, "pending_safety_checks", None) or []
            if pending:
                log.warning(
                    "pending_safety_checks on call_id=%s: %s",
                    getattr(computer_call, "call_id", ""),
                    pending,
                )

            if getattr(action, "type", None) == "navigate":
                nav_url = str(getattr(action, "url", ""))
                bad, matched = url_matches_blocked_fragments(nav_url, blocked)
                if bad:
                    return finish(
                        step_count=steps,
                        stopped_because=f"submit_gate_blocked_url:{matched}",
                        fields_touched=touched.copy(),
                        questions_for_user=[
                            (
                                "Navigation blocked: URL looked like submit/sign stage. "
                                "Preview: "
                                + nav_url[:200]
                            ),
                        ],
                    )

            emit(f"step {steps + 1}/{max_steps} action={getattr(action, 'type', action)!r}")

            try:
                ta0 = time.monotonic()
                stop = port.execute_model_action(action)
                dur_act = max(1, int((time.monotonic() - ta0) * 1000))
            except NotImplementedError as e:
                return finish(
                    step_count=steps,
                    stopped_because="unsupported_action",
                    fields_touched=touched.copy(),
                    questions_for_user=[str(e)],
                )
            except Exception as e:  # noqa: BLE001
                msg = str(e)[:700]
                return finish(
                    step_count=steps,
                    stopped_because="action_execution_error",
                    fields_touched=touched.copy(),
                    questions_for_user=[msg],
                )

            steps += 1
            action_type = getattr(action, "type", "?")
            step_log.append(f"{steps}:{action_type}")
            emit(f"OK executed {steps}:{action_type}")
            goal, target_ref = describe_cua_action(action)
            row_step_id = trace_row_offset + steps
            act_trace = trace_action_row(
                step_id=row_step_id,
                ts_iso=timeline.peek_ts(),
                goal=goal,
                action=str(action_type),
                target_ref=target_ref,
                duration_ms=dur_act,
                triggers_fired=[],
            )
            trace_events.append(act_trace)
            emit_trace_live(act_trace)
            timeline.advance(dur_act)

            if stop:
                return finish(
                    step_count=steps,
                    stopped_because=stop,
                    fields_touched=touched.copy(),
                    questions_for_user=[],
                )

            _try_kernel_benefitscal_terms_gate(port, emit)
            _try_kernel_benefitscal_dashboard_gate(port, emit)
            _try_kernel_benefitscal_apply_interstitial_gate(port, emit)

            # Brief poll only right after early actions (e.g. model clicked Sign In) so we do not
            # add latency to every click deeper in the apply flow.
            if _kernel_benefitscal_mfa_probe(
                port,
                emit,
                poll_for_seconds=2.0 if steps <= 2 else 0.0,
            ):
                emit("mfa: BenefitsCal email verification gate detected (DOM)")
                mfa_trace = trace_action_row(
                    step_id=row_step_id + 1,
                    ts_iso=timeline.peek_ts(),
                    goal="BenefitsCal email MFA — pause for operator code",
                    action="mfa_pause",
                    target_ref="input#securityQ",
                    duration_ms=1,
                    triggers_fired=[],
                )
                trace_events.append(mfa_trace)
                emit_trace_live(mfa_trace)
                timeline.advance(1, gap_ms=40)
                return finish(
                    step_count=steps,
                    stopped_because="mfa_email_code_required",
                    fields_touched=touched.copy(),
                    questions_for_user=[
                        "BenefitsCal is asking for the 6-digit email verification code (MFA).",
                        "Paste the code in the ClaimPilot intake chat to submit it into this browser session.",
                    ],
                )

            if action_type == "type":
                snippet = getattr(action, "text", "")
                touched[f"type_step_{steps}"] = _redact_typed_text_for_run_result(
                    snippet,
                    login_user=portal_login_username,
                    login_pass=portal_login_password,
                )

            port.pause_after_step(1.0)
            ts2 = time.monotonic()
            emit(f"screenshot: post-step capture (after step {steps})…")
            after_url = port.screenshot_image_url_for_model()
            emit(f"screenshot: post-step ready in {time.monotonic() - ts2:.1f}s")

            tr2 = time.monotonic()
            emit(f"Northstar: follow-up responses.create (completed steps={steps}/{max_steps})…")
            response = client.responses.create(
                model=model,
                previous_response_id=response.id,
                input=[
                    {
                        "type": "computer_call_output",
                        "call_id": computer_call.call_id,
                        "output": {
                            "type": "input_image",
                            "image_url": after_url,
                            "detail": img_detail,
                        },
                    },
                ],
                tools=tools,
            )
            emit(
                "Northstar: follow-up response in "
                f"{time.monotonic() - tr2:.1f}s id={getattr(response, 'id', '?')}"
            )

        return finish(
            step_count=steps,
            stopped_because="max_steps",
            fields_touched=touched.copy(),
            questions_for_user=[
                f"Reached max_steps={max_steps} without terminal model action.",
            ],
        )
    except Exception as e:  # noqa: BLE001
        log.exception("CUA loop failed")
        msg = str(e)[:900]
        snap = port.session_endpoints_snapshot()
        return finish(
            step_count=steps,
            stopped_because=f"fatal:{type(e).__name__}",
            fields_touched=touched.copy(),
            questions_for_user=[msg],
            eps=dict(snap) if snap else None,
        )


def execute_computer_action(computer: ComputerSession, action: object) -> str | None:
    """Runs one Northstar computer action on the Livecone session.

    Returns a stop reason string if the model requested terminal completion, otherwise None.

    Raises on unexpected errors from the Computers API.

    Unsupported / unknown action types produce a readable error so callers can bail.
    """

    a: Any = action
    typ = getattr(a, "type", None)
    if typ is None and isinstance(action, dict):
        typ = action.get("type")

    if typ == "click":
        btn = (
            getattr(a, "button", None)
            or (isinstance(action, dict) and action.get("button"))
            or "left"
        )
        x, y = int(getattr(a, "x")), int(getattr(a, "y"))
        if isinstance(btn, str) and btn.lower() == "right":
            computer.right_click(x, y)
        else:
            computer.click(x, y)
        return None

    if typ == "double_click":
        computer.double_click(int(a.x), int(a.y))
        return None

    if typ == "type":
        computer.type(str(a.text))
        return None

    if typ == "keypress":
        keys = getattr(a, "keys", ())
        flat = tuple(_flatten_key_sequence(keys))
        if not flat:
            raise ValueError("keypress missing keys")
        computer.hotkey(*flat)
        return None

    if typ == "scroll":
        dx = int(getattr(a, "scroll_x", None) or 0)
        dy = int(getattr(a, "scroll_y", None) or 0)
        x = int(getattr(a, "x", None) or DISPLAY_WIDTH // 2)
        y = int(getattr(a, "y", None) or DISPLAY_HEIGHT // 2)
        computer.scroll(dx, dy, x, y)
        return None

    if typ == "drag":
        path = getattr(a, "path", None) or []
        if len(path) < 2:
            raise ValueError("drag path needs at least two points")
        x1, y1 = int(path[0]["x"]), int(path[0]["y"])
        x2, y2 = int(path[-1]["x"]), int(path[-1]["y"])
        computer.drag(x1, y1, x2, y2)
        return None

    if typ == "move":
        # Northstar sometimes issues move before click; ignore — next click targets coordinates.
        log.warning("ignoring move action (not mapped); relying on subsequent click targets")
        return None

    if typ == "screenshot":
        computer.screenshot()
        return None

    if typ == "wait":
        computer.wait(2.0)
        return None

    if typ == "point_and_type":
        computer.click(int(a.x), int(a.y))
        computer.type(str(a.text))
        return None

    if typ == "mouse_down":
        computer.mouse_down(int(a.x), int(a.y))
        return None

    if typ == "mouse_up":
        computer.mouse_up(int(a.x), int(a.y))
        return None

    if typ == "key_down":
        kd = getattr(a, "keys", ()) or ()
        flat = tuple(_flatten_key_sequence(kd))
        for key in flat:
            computer.key_down(key)
        return None

    if typ == "key_up":
        ku = getattr(a, "keys", ()) or ()
        flat = tuple(_flatten_key_sequence(ku))
        for key in flat:
            computer.key_up(key)
        return None

    if typ in ("terminate",):
        stat = getattr(a, "status", "")
        result = getattr(a, "result", "")
        msg = getattr(a, "message", "") or getattr(a, "text", "") or ""
        log.info("terminate action: status=%s result=%s msg=%s", stat, result, msg)
        return "model_terminate"

    if typ == "answer":
        result = getattr(a, "result", "")
        log.info("answer action: result=%s", result)
        return "model_answer"

    if typ == "done":
        text = getattr(a, "text", "")
        log.info("done action: text=%s", text)
        return "model_done"

    if typ == "navigate":
        url = str(getattr(a, "url", ""))
        if not url:
            raise ValueError("navigate missing url")
        computer.navigate(url)
        return None

    raise NotImplementedError(f"unsupported computer action type: {typ!r} ({action!r})")


def _flatten_key_sequence(keys: object) -> list[str]:
    """Normalize key lists that may accidentally nest chord tuples."""

    if keys is None:
        return []

    flat: list[str] = []

    def walk(item: object) -> None:
        if isinstance(item, str):
            flat.append(item)
            return
        if isinstance(item, (list, tuple)):
            for x in item:
                walk(x)
            return

    walk(keys)
    return flat


def _responses_input_image_detail() -> str:
    """``auto`` unless env ``CLAIMPILOT_INPUT_IMAGE_DETAIL`` is ``low`` or ``high``."""

    v = (os.environ.get("CLAIMPILOT_INPUT_IMAGE_DETAIL") or "auto").strip().lower()
    if v in {"auto", "low", "high"}:
        return v
    return "auto"


def _tool_spec(viewport: Viewport, *, environment: str) -> dict[str, Any]:
    w, h = viewport
    return {
        "type": "computer_use",
        "display_width": w,
        "display_height": h,
        "environment": environment,
    }


KNOWN_BROWSER_ACTION_TYPES = frozenset(
    {
        "click",
        "right_click",
        "double_click",
        "type",
        "keypress",
        "key",
        "scroll",
        "drag",
        "move",
        "screenshot",
        "wait",
        "navigate",
        "point_and_type",
        "terminate",
        "answer",
        "done",
        "mouse_down",
        "mouse_up",
        "key_down",
        "key_up",
    }
)


def _output_item_field(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _json_to_action_namespace(action: dict[str, Any]) -> Any:
    """Turn JSON action blobs into namespaces so ``getattr(.., \"x\")`` paths work."""

    def walk(val: Any) -> Any:
        if isinstance(val, dict):
            return SimpleNamespace(**{k: walk(v) for k, v in val.items()})
        if isinstance(val, list):
            return [walk(x) for x in val]
        return val

    return walk(action)


def _parse_function_call_arguments(args_raw: str) -> dict[str, Any] | None:
    """Parse ``function_call.arguments``; unwrap if the payload is JSON encoded twice."""

    s = str(args_raw or "").strip()
    if not s:
        return None
    try:
        val: Any = json.loads(s)
    except json.JSONDecodeError:
        return None
    if isinstance(val, str):
        try:
            val = json.loads(val)
        except json.JSONDecodeError:
            return None
    return val if isinstance(val, dict) else None


def _first_nested_browser_action(obj: Any) -> dict[str, Any] | None:
    """Depth-first search for a dict carrying a browser tool ``type`` (Northstar nests vary)."""

    if isinstance(obj, dict):
        t = obj.get("type")
        if isinstance(t, str) and t in KNOWN_BROWSER_ACTION_TYPES:
            return dict(obj)
        for v in obj.values():
            found = _first_nested_browser_action(v)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for elt in obj:
            found = _first_nested_browser_action(elt)
            if found is not None:
                return found
    return None


def _tool_call_candidate_ids(item: Any) -> list[str]:
    """Different Responses builds use ``call_id``, ``id``, or ``tool_call_id``."""

    out: list[str] = []
    for key in ("call_id", "tool_call_id", "id"):
        v = _output_item_field(item, key)
        if v is None or v is False:
            continue
        s = str(v).strip()
        if s:
            out.append(s)
    return out


def _explicit_fc_action_candidates(root: dict[str, Any]) -> dict[str, Any] | None:
    cc = root.get("computer_call")
    if isinstance(cc, dict):
        act = cc.get("action")
        if isinstance(act, dict) and act.get("type") in KNOWN_BROWSER_ACTION_TYPES:
            return dict(act)

    inner_action = root.get("action")
    if isinstance(inner_action, dict) and inner_action.get("type") in KNOWN_BROWSER_ACTION_TYPES:
        return dict(inner_action)

    if root.get("type") in KNOWN_BROWSER_ACTION_TYPES:
        return dict(root)

    nested_in = root.get("input")
    if isinstance(nested_in, dict):
        ain = nested_in.get("action")
        if isinstance(ain, dict) and ain.get("type") in KNOWN_BROWSER_ACTION_TYPES:
            return dict(ain)

    tools = root.get("tool_calls")
    if isinstance(tools, list) and tools:
        first = tools[0]
        if isinstance(first, dict):
            inner = first.get("function") or first
            inner_args = inner.get("arguments") if isinstance(inner, dict) else None
            if isinstance(inner_args, str):
                nested_root = _parse_function_call_arguments(inner_args)
                if nested_root:
                    cand = _explicit_fc_action_candidates(nested_root)
                    if cand is None:
                        cand = _first_nested_browser_action(nested_root)
                    return cand

    result = root.get("result")
    if isinstance(result, dict):
        cand = _explicit_fc_action_candidates(result) or _first_nested_browser_action(result)
        return cand

    return None


def _computer_from_function_call_item(item: Any) -> Any | None:
    """Northstar occasionally emits ``function_call`` instead of ``computer_call`` — normalize."""

    if _output_item_field(item, "type") != "function_call":
        return None
    name = str(_output_item_field(item, "name", "") or "").strip().lower().replace("-", "_")
    args_field = _output_item_field(item, "arguments")

    root: dict[str, Any] | None
    args_raw = ""
    if isinstance(args_field, dict):
        root = dict(args_field)
    else:
        args_raw = str(args_field or "")
        root = _parse_function_call_arguments(args_raw)
    if root is None:
        log.warning(
            "function_call.arguments JSON unreadable (%r); preview=%s",
            name,
            args_raw[:220],
        )
        return None

    action_dict = (
        _explicit_fc_action_candidates(root)
        or _first_nested_browser_action(root)
    )

    if not action_dict or action_dict.get("type") not in KNOWN_BROWSER_ACTION_TYPES:
        try:
            debug_blob = args_raw if str(args_raw).strip() else json.dumps(root, default=str)
        except Exception:  # noqa: BLE001
            debug_blob = repr(root)[:1200]
        log.warning(
            "function_call arguments did not yield a browser action (name=%r); payload=%s",
            name,
            debug_blob[:1200],
        )
        return None

    cid = ""
    for candidate in _tool_call_candidate_ids(item):
        if candidate:
            cid = candidate
            break
    if not cid:
        try:
            dbg = args_raw if str(args_raw).strip() else json.dumps(root, default=str)
        except Exception:  # noqa: BLE001
            dbg = repr(root)
        log.warning(
            "function_call missing call_id/tool_call_id/id — cannot ACK to Northstar "
            "(name=%r payload=%s)",
            name,
            dbg[:400],
        )
        return None
    action_ns = _json_to_action_namespace(action_dict)

    log.info(
        "Northstar emitted function_call (name=%s) — mapping to computer_call call_id=%s action=%s",
        name or "?",
        cid,
        getattr(action_ns, "type", action_dict.get("type")),
    )
    return SimpleNamespace(
        call_id=str(cid),
        action=action_ns,
        pending_safety_checks=list(_output_item_field(item, "pending_safety_checks", []) or []),
        type="computer_call",
    )


def _find_computer_call(response: Any) -> Any | None:
    outputs = getattr(response, "output", None) or []
    for item in outputs:
        t = _output_item_field(item, "type")
        if t == "computer_call":
            return item

    for item in outputs:
        shim = _computer_from_function_call_item(item)
        if shim is not None:
            return shim
    return None


def _northstar_response_diagnostics(response: Any) -> list[str]:
    """Structured hints when the Responses payload has no ``computer_call`` (UI + stderr)."""

    out: list[str] = []
    st = getattr(response, "status", None)
    if st is not None and st != "completed":
        out.append(
            "response.status is not 'completed' — the model invocation may have failed "
            f"or been truncated ({st=!r})."
        )
    err = getattr(response, "error", None)
    if isinstance(err, dict) and err:
        msg = err.get("message") or err.get("code") or str(err)
        snippet = str(msg)[:450]
        if snippet:
            out.append(f"response.error: {snippet}")
    elif err:
        out.append(f"response.error: {str(err)[:450]}")

    outputs = getattr(response, "output", None) or []
    if not outputs:
        out.append(
            "response.output was empty (oversized image, policy filter, or API error are common)."
        )
    kinds = _response_output_types(outputs)
    if kinds:
        out.append(f"response.output types observed: [{', '.join(kinds)}]")
        if kinds == ["message"]:
            out.append(_message_blocks_debug_summary(outputs))
            usage = getattr(response, "usage", None)
            inp = getattr(usage, "input_tokens", None) if usage is not None else None
            outp = getattr(usage, "output_tokens", None) if usage is not None else None
            if isinstance(inp, int) and isinstance(outp, int) and inp > 8000 and outp < 200:
                out.append(
                    "Very low output vs high input tokens often means refusal, truncation, "
                    "or overloaded context — try CLAIMPILOT_INPUT_IMAGE_DETAIL=low, fewer prior "
                    "turns, or a simpler landing page."
                )
        if kinds == ["function_call"]:
            out.append(
                "Search API stderr for: function_call arguments did not yield a browser action "
                "(payload includes the raw tool JSON so parsers can be extended)."
            )
        if kinds == ["reasoning"]:
            out.append(
                "Only 'reasoning' blocks were returned; Northstar needed a visible computer_call. "
                "Try CLAIMPILOT_INPUT_IMAGE_DETAIL=low or retry once."
            )

    rid = getattr(response, "id", None)
    if rid:
        out.append(f"response.id={str(rid)[:120]} (for Lightcone / support logs).")

    usage = getattr(response, "usage", None)
    if usage is not None:
        inp = getattr(usage, "input_tokens", None)
        outp = getattr(usage, "output_tokens", None)
        tot = getattr(usage, "total_tokens", None)
        if inp is not None or outp is not None or tot is not None:
            out.append(f"usage tokens≈ in={inp} out={outp} total={tot}")
    return out


def _response_output_types(outputs: list[Any]) -> list[str]:
    kinds: list[str] = []
    for item in outputs:
        if isinstance(item, dict):
            kinds.append(str(item.get("type", "?")))
        else:
            kinds.append(str(getattr(item, "type", "?")))
    return kinds


def _message_block_plain_text(block: Any) -> str:
    """Normalize Responses message content (``output_text``, ``refusal``, legacy ``text``)."""

    if isinstance(block, dict):
        btype = str(block.get("type", ""))
        if btype == "refusal":
            return str(block.get("refusal", "")).strip()
        tx = block.get("text")
        if tx is not None:
            return str(tx).strip()
        return ""

    btype = str(getattr(block, "type", "") or "")
    if btype == "refusal":
        return str(getattr(block, "refusal", None) or "").strip()
    txt = getattr(block, "text", None)
    if txt is not None:
        return str(txt).strip()
    return ""


def _iterate_message_outputs(response: Any) -> Any:
    for item in getattr(response, "output", None) or []:
        itype = getattr(item, "type", None)
        content = getattr(item, "content", None)
        if isinstance(item, dict):
            itype = item.get("type", itype)
            content = item.get("content", content)
        if itype != "message":
            continue
        yield content or []


def _log_assistant_messages(response: Any) -> None:
    for msg_content in _iterate_message_outputs(response):
        for block in msg_content:
            snippet = _message_block_plain_text(block)
            if not snippet:
                continue
            bt = getattr(block, "type", None) if not isinstance(block, dict) else block.get("type")
            if bt == "refusal":
                log.info("Northstar refusal: %s", snippet)
            else:
                log.info("Northstar says: %s", snippet)


def northstar_assistant_text_chunks(
    response: Any,
    *,
    max_chunks: int = 4,
    max_chars: int = 900,
) -> list[str]:
    """Plain-text from assistant ``message`` items (shown in UI when there is no computer_call)."""

    chunks: list[str] = []
    for msg_content in _iterate_message_outputs(response):
        for block in msg_content:
            stripped = _message_block_plain_text(block)
            bt = getattr(block, "type", None) if not isinstance(block, dict) else block.get("type")
            if bt == "refusal" and stripped:
                stripped = f"[model refusal] {stripped}"
            if not stripped:
                continue
            if len(stripped) > max_chars:
                stripped = stripped[: max_chars - 1] + "…"
            chunks.append(stripped)
            if len(chunks) >= max_chunks:
                return chunks
    return chunks


def _message_blocks_debug_summary(output_items: list[Any], *, limit: int = 800) -> str:
    parts: list[str] = []
    for item in output_items:
        t = getattr(item, "type", None) if not isinstance(item, dict) else item.get("type")
        if t != "message":
            continue
        if isinstance(item, dict):
            content = item.get("content")
        else:
            content = getattr(item, "content", None)
        for block in content or []:
            if isinstance(block, dict):
                bt = block.get("type", "?")
            else:
                bt = getattr(block, "type", "?")
            excerpt = _message_block_plain_text(block)
            excerpt = excerpt[:300] + ("…" if len(excerpt) > 300 else "")
            parts.append(f"message.content[{bt}]={excerpt!r}")
    blob = "; ".join(parts) if parts else "(message with no parsed content)"
    return blob[:limit]


def no_computer_call_questions(response: Any) -> list[str]:
    """Human-facing lines when Northstar omitted a ``computer_call``."""

    prelude = (
        "Northstar did not return a browser/computer_use action this turn "
        "(no computer_call in the API response)."
    )
    excerpts = northstar_assistant_text_chunks(response)
    diag = _northstar_response_diagnostics(response)
    tip = (
        " If screenshots are huge (Kernel data URLs), set "
        "CLAIMPILOT_INPUT_IMAGE_DETAIL=low in .env. "
        "Stderr echoes lines prefixed with northstar_diag during the loop."
    )
    if excerpts:
        return [prelude, *excerpts, *diag]
    follow = (
        " There was no assistant text block on this response."
        " Check stderr for preceding ‘northstar_diag: …’ lines and ‘Northstar (no computer_call)’. "
        f"{tip.strip()}"
    )
    return [prelude + follow, *diag]


def run_browser_cua_loop(
    client: Lightcone,
    brief: AgentBrief,
    *,
    entry_url_override: str | None = None,
    max_steps: int = 10,
    model: str = "tzafon.northstar-cua-fast",
    viewport: Viewport | None = None,
    emit: Callable[[str], None] | None = None,
    kernel_api_key: str | None = None,
    trace_sink: TraceSink = None,
    session_sink: SessionSink = None,
    kernel_browser_profile: str | None = None,
    kernel_profile_save_changes: bool = False,
    kernel_browser_timeout_seconds: int = 7200,
    portal_login_username: str | None = None,
    portal_login_password: str | None = None,
    playwright_seed_login: bool = True,
    resume_kernel_session_id: str | None = None,
) -> RunResult:
    """Run CUA: Kernel browser when ``KERNEL_API_KEY`` is configured, else Lightcone hosted."""

    vw, vh = viewport or (DISPLAY_WIDTH, DISPLAY_HEIGHT)

    emit = emit or log.info

    kk = (kernel_api_key or "").strip()
    k_profile_opt = (kernel_browser_profile or "").strip() or None
    if kk:
        try:
            from claimpilot.kernel_browser_cua_loop import run_kernel_browser_cua_loop
        except ImportError as e:
            return RunResult(
                step_count=0,
                stopped_because="kernel_import_error",
                fields_touched={},
                questions_for_user=[
                    f"Kernel browser path requested but Python package missing: ({e}); "
                    "run `uv add kernel` and retry.",
                ],
            )

        emit("KERNEL_API_KEY set — using Kernel browser (browser_live_view_url) + Northstar")
        return run_kernel_browser_cua_loop(
            client,
            brief,
            kernel_api_key=kk,
            entry_url_override=entry_url_override,
            max_steps=max_steps,
            model=model,
            viewport=viewport or (DISPLAY_WIDTH, DISPLAY_HEIGHT),
            emit=emit,
            trace_sink=trace_sink,
            session_sink=session_sink,
            kernel_browser_profile=k_profile_opt,
            kernel_profile_save_changes=kernel_profile_save_changes,
            kernel_browser_timeout_seconds=kernel_browser_timeout_seconds,
            portal_login_username=portal_login_username,
            portal_login_password=portal_login_password,
            playwright_seed_login=playwright_seed_login,
            resume_kernel_session_id=(resume_kernel_session_id or "").strip() or None,
        )

    emit("starting Lightcone browser + CUA loop")

    try:
        with client.computer.create(kind="browser") as computer:
            port = LightconeBrowserPort(computer)
            return _run_browser_cua_iteration(
                client,
                brief=brief,
                port=port,
                viewport=(vw, vh),
                max_steps=max_steps,
                model=model,
                entry_url_override=entry_url_override,
                emit=emit,
                trace_sink=trace_sink,
                session_sink=session_sink,
                portal_login_username=portal_login_username,
                portal_login_password=portal_login_password,
                playwright_seed_login=playwright_seed_login,
            )
    except Exception as e:  # noqa: BLE001
        log.exception("Lightcone browser session unavailable")
        msg = str(e)[:900]
        return RunResult(
            step_count=0,
            stopped_because=f"fatal:{type(e).__name__}",
            fields_touched={},
            questions_for_user=[msg],
            session_id=None,
            session_endpoints=None,
            step_events=[],
        )
