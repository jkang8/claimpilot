"""Kernel cloud browser + Lightcone Northstar CUA loop (recommended Lightcone integration).

See https://docs.lightcone.ai/integrations/kernel/ — Kernel runs the Chrome session
(including ``browser_live_view_url``); Lightcone provides Northstar responses.
"""

from __future__ import annotations

import base64
import json
import logging
import time
from collections.abc import Callable
from typing import Any

from kernel import Kernel
from tzafon import Lightcone

from claimpilot.contracts import AgentBrief, RunResult
from claimpilot.cua_loop import (
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    SessionSink,
    TraceSink,
    Viewport,
    _run_browser_cua_iteration,
)
from claimpilot.kernel_mfa_hold import hold_browser_for_mfa, pop_held
from claimpilot.kernel_playwright_apply_interstitial import (
    run_playwright_apply_flow_interstitial,
)
from claimpilot.kernel_playwright_dashboard import (
    run_playwright_apply_for_benefits_from_dashboard,
)
from claimpilot.kernel_playwright_login import run_playwright_login_seed
from claimpilot.kernel_playwright_mfa import run_playwright_mfa_probe
from claimpilot.kernel_playwright_terms import run_playwright_accept_benefitscal_terms

log = logging.getLogger(__name__)


def _endpoints_from_kernel_browser_create(created: object) -> dict[str, str]:
    """Normalize Kernel SDK browser response into endpoint keys ClaimPilot understands."""

    out: dict[str, str] = {}
    dumped: dict[str, Any] | None = None
    try:
        if hasattr(created, "model_dump"):
            dumped = created.model_dump(mode="python")  # type: ignore[assignment]
    except Exception:  # noqa: BLE001
        dumped = None
    if isinstance(dumped, dict):
        for k, v in dumped.items():
            if not isinstance(k, str) or not isinstance(v, str):
                continue
            s = v.strip()
            if not s:
                continue
            lk = k.lower()
            if lk in {"browser_live_view_url", "live_view_url"} or (
                "live" in lk and ("view" in lk or "stream" in lk) and s.startswith("http")
            ):
                out.setdefault("browser_live_view_url", s)
            if "cdp" in lk and s.startswith(("ws://", "wss://")):
                out.setdefault("cdp_ws_url", s)

    for attr, dest in (
        ("browser_live_view_url", "browser_live_view_url"),
        ("live_view_url", "browser_live_view_url"),
        ("stream_url", "browser_live_view_url"),
        ("live_stream_url", "browser_live_view_url"),
        ("cdp_ws_url", "cdp_ws_url"),
        ("websocket_url", "cdp_ws_url"),
    ):
        v = getattr(created, attr, None)
        if not isinstance(v, str):
            continue
        val = v.strip()
        if not val:
            continue
        if dest == "browser_live_view_url":
            if not val.startswith(("http://", "https://")):
                continue
            out.setdefault("browser_live_view_url", val)
            continue
        if not val.startswith(("ws://", "wss://")):
            continue
        out.setdefault("cdp_ws_url", val)
    return out


_NS_TO_KERNEL = {
    "control": "Ctrl",
    "ctrl": "Ctrl",
    "meta": "Meta",
    "alt": "Alt",
    "shift": "Shift",
    "enter": "Return",
    "escape": "Escape",
    "esc": "Escape",
    "backspace": "BackSpace",
    "tab": "Tab",
    "space": "space",
    "pageup": "Page_Up",
    "pagedown": "Page_Down",
}


def _flatten_ns_keys(keys: object) -> list[str]:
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

    walk(keys)
    return flat


def _kernel_chords_from_ns_keys(keys: object) -> list[str]:
    """Northstar emits nested chords; Kernel ``press_key`` wants ``Ctrl+v`` style entries."""

    raw = _flatten_ns_keys(keys)
    if not raw:
        return []
    if len(raw) == 1 and isinstance(keys, str):
        tl = keys.lower()
        return [_NS_TO_KERNEL.get(tl, keys)]
    return ["+".join(_NS_TO_KERNEL.get(t.lower(), t) for t in raw)]


def _screenshot_data_url(kernel: Kernel, browser_id: str) -> str:
    png = kernel.browsers.computer.capture_screenshot(browser_id).read()
    b64 = base64.standard_b64encode(png).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _playwright_goto(kernel: Kernel, browser_id: str, url: str) -> None:
    code = "await page.goto(" + json.dumps(url) + ");"
    kernel.browsers.playwright.execute(browser_id, code=code)


def execute_kernel_action(
    kernel: Kernel,
    browser_id: str,
    action: object,
    *,
    viewport: tuple[int, int],
) -> str | None:
    """Execute one computer_call action on Kernel. Returns terminal stop marker or None."""

    a: Any = action
    typ = getattr(a, "type", None)
    if typ is None and isinstance(action, dict):
        typ = action.get("type")

    comp = kernel.browsers.computer
    vw, vh = viewport

    if typ == "click":
        btn = (
            getattr(a, "button", None)
            or (isinstance(action, dict) and action.get("button"))
            or "left"
        )
        x, y = int(getattr(a, "x")), int(getattr(a, "y"))
        if isinstance(btn, str) and btn.lower() == "right":
            comp.click_mouse(browser_id, x=x, y=y, button="right")
        else:
            comp.click_mouse(browser_id, x=x, y=y)
        return None

    if typ == "double_click":
        x, y = int(getattr(a, "x")), int(getattr(a, "y"))
        comp.click_mouse(browser_id, x=x, y=y, num_clicks=2)
        return None

    if typ == "right_click":
        x, y = int(getattr(a, "x")), int(getattr(a, "y"))
        comp.click_mouse(browser_id, x=x, y=y, button="right")
        return None

    if typ == "type":
        comp.type_text(browser_id, text=str(getattr(a, "text")))
        return None

    if typ in ("keypress", "key"):
        chords = _kernel_chords_from_ns_keys(getattr(a, "keys", ()))
        if not chords:
            raise ValueError("keypress/key missing keys")
        comp.press_key(browser_id, keys=chords)
        return None

    if typ == "scroll":
        dx = int(getattr(a, "scroll_x", None) or getattr(a, "dx", None) or 0)
        dy = int(getattr(a, "scroll_y", None) or getattr(a, "dy", None) or 0)
        x = int(getattr(a, "x", None) or vw // 2)
        y = int(getattr(a, "y", None) or vh // 2)
        comp.scroll(browser_id, x=x, y=y, delta_x=dx, delta_y=dy)
        return None

    if typ == "drag":
        path_raw = getattr(a, "path", None) or []
        if len(path_raw) < 2:
            raise ValueError("drag path needs at least two points")
        path: list[list[int]] = []
        for pt in path_raw:
            path.append([int(pt["x"]), int(pt["y"])])
        comp.drag_mouse(browser_id, path=path)
        return None

    if typ == "move":
        log.warning("ignoring move action; next click pins coordinates")
        return None

    if typ == "screenshot":
        kernel.browsers.computer.capture_screenshot(browser_id)
        return None

    if typ == "wait":
        time.sleep(2.0)
        return None

    if typ == "point_and_type":
        comp.click_mouse(browser_id, x=int(getattr(a, "x")), y=int(getattr(a, "y")))
        comp.type_text(browser_id, text=str(getattr(a, "text")))
        return None

    if typ == "mouse_down":
        mx, my = int(getattr(a, "x")), int(getattr(a, "y"))
        comp.click_mouse(browser_id, x=mx, y=my, click_type="down")
        return None

    if typ == "mouse_up":
        mx, my = int(getattr(a, "x")), int(getattr(a, "y"))
        comp.click_mouse(browser_id, x=mx, y=my, click_type="up")
        return None

    if typ == "key_down":
        raise NotImplementedError("key_down unsupported on Kernel path — escalate to Kernel SDK")
    if typ == "key_up":
        raise NotImplementedError("key_up unsupported on Kernel path")

    if typ in ("terminate",):
        log.info(
            "terminate action: status=%s result=%s",
            getattr(a, "status", ""),
            getattr(a, "result", ""),
        )
        return "model_terminate"

    if typ == "answer":
        log.info("answer action: result=%s", getattr(a, "result", ""))
        return "model_answer"

    if typ == "done":
        log.info("done action: text=%s", getattr(a, "text", ""))
        return "model_done"

    if typ == "navigate":
        url = str(getattr(a, "url", ""))
        if not url:
            raise ValueError("navigate missing url")
        _playwright_goto(kernel, browser_id, url)
        return None

    raise NotImplementedError(f"unsupported Kernel action type: {typ!r} ({action!r})")


class KernelBrowserPort:
    __slots__ = (
        "_kernel",
        "_browser_id",
        "_endpoints",
        "_viewport",
        "_benefitscal_skip_apply_goto",
    )

    def __init__(
        self,
        kernel: Kernel,
        browser_id: str,
        endpoints: dict[str, str],
        viewport: tuple[int, int],
    ) -> None:
        self._kernel = kernel
        self._browser_id = browser_id
        self._endpoints = dict(endpoints)
        self._viewport = viewport
        self._benefitscal_skip_apply_goto = False

    @property
    def session_id(self) -> str | None:
        return self._browser_id

    def prepare_display(self, _width: int, _height: int) -> None:
        """Viewport is fixed when the Kernel session was created."""
        return None

    def session_endpoints_snapshot(self) -> dict[str, str]:
        return dict(self._endpoints)

    def navigate(self, url: str) -> None:
        _playwright_goto(self._kernel, self._browser_id, url)

    def screenshot_image_url_for_model(self) -> str:
        return _screenshot_data_url(self._kernel, self._browser_id)

    def pause_after_step(self, seconds: float) -> None:
        time.sleep(seconds)

    def execute_model_action(self, action: object) -> str | None:
        return execute_kernel_action(
            self._kernel,
            self._browser_id,
            action,
            viewport=self._viewport,
        )

    def try_playwright_seed_login(
        self,
        username: str,
        password: str,
        emit: Callable[[str], None],
        *,
        enabled: bool,
    ) -> dict[str, Any]:
        """Log in via Kernel ``playwright.execute`` (BenefitsCal ``model`` locators).

        Returns ``ok``, ``validation_messages`` (portal copy scraped after submit), and
        optional ``step`` / ``err`` for observability.
        """

        if not enabled:
            return {"ok": False, "validation_messages": [], "step": "disabled"}
        emit("playwright seed: locator-based login (Kernel execute)")
        out = run_playwright_login_seed(
            playwright_execute=self._kernel.browsers.playwright.execute,
            browser_id=self._browser_id,
            username=username,
            password=password,
        )
        ok = bool(out.get("ok"))
        step = str(out.get("step", ""))
        err = str(out.get("err", ""))[:400]
        lines = [
            str(x).strip()
            for x in (out.get("validation_messages") or [])
            if str(x).strip()
        ][:12]
        for line in lines:
            emit(f"playwright seed: portal_validation: {line[:320]}")
        if err:
            emit(f"playwright seed: ok={ok} step={step!r} err={err!r}")
        else:
            emit(f"playwright seed: ok={ok} step={step!r}")
        return {
            "ok": ok,
            "validation_messages": lines,
            "step": step,
            "err": err or None,
        }

    def detect_benefitscal_email_mfa(self) -> bool:
        """True when BenefitsCal shows the email one-time code field (post-login MFA)."""

        return run_playwright_mfa_probe(
            playwright_execute=self._kernel.browsers.playwright.execute,
            browser_id=self._browser_id,
        )

    def try_accept_benefitscal_terms(self) -> dict[str, Any]:
        """If BenefitsCal **Use Terms** is shown, click **I ACCEPT**; otherwise no-op."""

        return run_playwright_accept_benefitscal_terms(
            playwright_execute=self._kernel.browsers.playwright.execute,
            browser_id=self._browser_id,
        )

    def try_apply_for_benefits_from_dashboard(self) -> dict[str, Any]:
        """From the BenefitsCal dashboard, drive into the Apply for Benefits flow.

        Prefer **CONTINUE** on ``Finish Your Application`` when a draft exists; else
        ``Start a new application`` on ``Apply for Benefits``; else ``page.goto``
        of ``/ApplyForBenefits/ABHLT``. No-ops when not on the dashboard.
        """

        out = run_playwright_apply_for_benefits_from_dashboard(
            playwright_execute=self._kernel.browsers.playwright.execute,
            browser_id=self._browser_id,
            skip_goto_fallback=self._benefitscal_skip_apply_goto,
        )
        if isinstance(out, dict) and out.get("via") == "goto_rejected_back_to_dashboard":
            self._benefitscal_skip_apply_goto = True
        return out

    def try_apply_flow_interstitial(self) -> dict[str, Any]:
        """Click BenefitsCal apply intro gates (**BEGIN**, Helpful Tips **Next**) when shown."""

        return run_playwright_apply_flow_interstitial(
            playwright_execute=self._kernel.browsers.playwright.execute,
            browser_id=self._browser_id,
        )


def run_kernel_browser_cua_loop(
    client: Lightcone,
    brief: AgentBrief,
    *,
    kernel_api_key: str,
    entry_url_override: str | None = None,
    max_steps: int = 60,
    model: str = "tzafon.northstar-cua-fast",
    viewport: Viewport | None = None,
    emit: Callable[[str], None] | None = None,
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
    """Northstar CUA loop on a Kernel browser (same iteration as hosted Lightcone)."""

    vw, vh = viewport or (DISPLAY_WIDTH, DISPLAY_HEIGHT)
    emit = emit or log.info

    sid: str | None = None
    endpoints: dict[str, str] = {}
    resume_sid = (resume_kernel_session_id or "").strip() or None

    kernel_client = Kernel(api_key=kernel_api_key.strip())
    rr: RunResult | None = None

    if resume_sid:
        emit(f"resuming held Kernel browser {resume_sid!r} — Northstar CUA from current page")
    else:
        emit("starting Kernel browser + Lightcone Northstar CUA loop")

    profile_name = (kernel_browser_profile or "").strip()
    browser_kwargs: dict[str, Any] = {
        "stealth": True,
        "headless": False,
        "viewport": {"width": vw, "height": vh},
        "timeout_seconds": kernel_browser_timeout_seconds,
    }
    emit(f"kernel browser timeout_seconds={kernel_browser_timeout_seconds}")
    if profile_name:
        browser_kwargs["profile"] = {
            "name": profile_name,
            "save_changes": kernel_profile_save_changes,
        }
        emit(
            f"kernel browser profile {profile_name!r} "
            f"(save_changes={kernel_profile_save_changes}) — "
            "reuse this name after logging in once to stay signed in across runs."
        )

    try:
        if resume_sid:
            held = pop_held(resume_sid)
            if held is None:
                emit(f"resume: no held browser for session_id={resume_sid!r}")
                return RunResult(
                    step_count=0,
                    stopped_because="needs_user_input",
                    fields_touched={},
                    questions_for_user=[
                        "No held Kernel browser matches that session id — it may have expired, "
                        "already been resumed, or the run never paused on MFA.",
                        "Start a fresh run from the portal entry, or paste a new MFA code if the portal asks again.",
                    ],
                    session_id=resume_sid,
                    session_endpoints=None,
                    step_events=[],
                    trace_events=[],
                )
            sid = held.browser_id
            endpoints = dict(held.endpoints)
            rvw, rvh = held.viewport
            port = KernelBrowserPort(held.kernel, sid, endpoints, (rvw, rvh))
            rr = _run_browser_cua_iteration(
                client,
                brief=brief,
                port=port,
                viewport=(rvw, rvh),
                max_steps=max_steps,
                model=model,
                entry_url_override=entry_url_override,
                emit=emit,
                trace_sink=trace_sink,
                session_sink=session_sink,
                portal_login_username=portal_login_username,
                portal_login_password=portal_login_password,
                playwright_seed_login=False,
                skip_entry_navigation=True,
            )
            if rr.stopped_because == "mfa_email_code_required" and sid:
                hold_browser_for_mfa(sid, kernel_client, sid, (rvw, rvh), endpoints)
                emit(f"mfa: holding Kernel browser {sid} until code submitted via /api/session/mfa")
            return rr

        created = kernel_client.browsers.create(**browser_kwargs)
        sid = created.session_id
        endpoints = _endpoints_from_kernel_browser_create(created)

        port = KernelBrowserPort(kernel_client, sid, endpoints, (vw, vh))

        rr = _run_browser_cua_iteration(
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
        if rr.stopped_because == "mfa_email_code_required" and sid:
            hold_browser_for_mfa(sid, kernel_client, sid, (vw, vh), endpoints)
            emit(f"mfa: holding Kernel browser {sid} until code submitted via /api/session/mfa")
        return rr

    except Exception as e:  # noqa: BLE001
        log.exception("Kernel CUA loop failed")
        msg = str(e)[:900]
        rr = RunResult(
            step_count=0,
            stopped_because=f"fatal:{type(e).__name__}",
            fields_touched={},
            questions_for_user=[msg],
            session_id=sid,
            session_endpoints=dict(endpoints) if endpoints else None,
            step_events=[],
        )
        return rr
    finally:
        if sid is not None and (rr is None or rr.stopped_because != "mfa_email_code_required"):
            try:
                kernel_client.browsers.delete_by_id(sid)
                emit(f"terminated Kernel browser {sid}")
            except Exception:  # noqa: BLE001
                log.warning("Kernel browser delete failed for %s", sid, exc_info=True)
