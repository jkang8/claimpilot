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

from claimpilot.brief import render_cua_user_text
from claimpilot.contracts import AgentBrief, RunResult
from claimpilot.cua_loop import (
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    Viewport,
    _find_computer_call,
    _log_assistant_messages,
    _tool_spec,
    no_computer_call_questions,
)
from claimpilot.safety import normalize_fragments, url_matches_blocked_fragments

log = logging.getLogger(__name__)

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
) -> RunResult:
    """Runs CUA with a Kernel-hosted browser."""

    vw, vh = viewport or (DISPLAY_WIDTH, DISPLAY_HEIGHT)
    blocked = normalize_fragments(brief.blocked_url_fragments)
    emit = emit or log.info

    steps = 0
    step_log: list[str] = []
    touched: dict[str, str] = {}

    sid: str | None = None
    endpoints: dict[str, str] = {}

    emit("starting Kernel browser + Lightcone Northstar CUA loop")

    instructions = render_cua_user_text(brief)
    tools = [_tool_spec((vw, vh), environment="browser")]
    viewport_pair = (vw, vh)

    kernel_client = Kernel(api_key=kernel_api_key.strip())

    try:
        created = kernel_client.browsers.create(
            stealth=True,
            headless=False,
            viewport={"width": vw, "height": vh},
        )
        sid = created.session_id
        if created.browser_live_view_url:
            endpoints["browser_live_view_url"] = created.browser_live_view_url
        if created.cdp_ws_url:
            endpoints["cdp_ws_url"] = created.cdp_ws_url

        def finish(
            *,
            step_count: int,
            stopped_because: str,
            fields_touched: dict[str, str],
            questions_for_user: list[str],
            raw_log_path: str | None = None,
        ) -> RunResult:
            eps = dict(endpoints) if endpoints else {}
            return RunResult(
                step_count=step_count,
                stopped_because=stopped_because,
                fields_touched=fields_touched,
                questions_for_user=questions_for_user,
                raw_log_path=raw_log_path,
                session_id=sid,
                session_endpoints=eps or None,
                step_events=list(step_log),
            )

        entry_url: str | None = None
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
                )
            emit(f"navigate entry {entry_url!r}")
            _playwright_goto(kernel_client, sid, entry_url)

        boot_img = _screenshot_data_url(kernel_client, sid)

        response = client.responses.create(
            model=model,
            input=[
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": instructions},
                        {"type": "input_image", "image_url": boot_img, "detail": "auto"},
                    ],
                },
            ],
            tools=tools,
        )

        while steps < max_steps:
            computer_call = _find_computer_call(response)
            _log_assistant_messages(response)

            if computer_call is None:
                emit("no computer_call output — exiting loop cleanly")
                return finish(
                    step_count=steps,
                    stopped_because="no_computer_call",
                    fields_touched=touched.copy(),
                    questions_for_user=no_computer_call_questions(response),
                )

            action = getattr(computer_call, "action", None)
            if getattr(action, "type", None) == "navigate":
                nav_url = str(getattr(action, "url", ""))
                bad2, matched2 = url_matches_blocked_fragments(nav_url, blocked)
                if bad2:
                    return finish(
                        step_count=steps,
                        stopped_because=f"submit_gate_blocked_url:{matched2}",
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
                stop = execute_kernel_action(
                    kernel_client,
                    sid,
                    action,
                    viewport=viewport_pair,
                )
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

            if action_type == "type":
                snippet = str(getattr(action, "text", ""))
                clipped = snippet[:80] + "…" if len(snippet) > 80 else snippet
                touched[f"type_step_{steps}"] = clipped

            if stop:
                return finish(
                    step_count=steps,
                    stopped_because=stop,
                    fields_touched=touched.copy(),
                    questions_for_user=[],
                )

            time.sleep(1.0)
            after_img = _screenshot_data_url(kernel_client, sid)

            response = client.responses.create(
                model=model,
                previous_response_id=response.id,
                input=[
                    {
                        "type": "computer_call_output",
                        "call_id": computer_call.call_id,
                        "output": {"type": "input_image", "image_url": after_img, "detail": "auto"},
                    },
                ],
                tools=tools,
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
        log.exception("Kernel CUA loop failed")
        msg = str(e)[:900]
        return RunResult(
            step_count=steps,
            stopped_because=f"fatal:{type(e).__name__}",
            fields_touched=touched.copy(),
            questions_for_user=[msg],
            session_id=sid,
            session_endpoints=dict(endpoints) if endpoints else None,
            step_events=list(step_log),
        )
    finally:
        if sid is not None:
            try:
                kernel_client.browsers.delete_by_id(sid)
                emit(f"terminated Kernel browser {sid}")
            except Exception:  # noqa: BLE001
                log.warning("Kernel browser delete failed for %s", sid, exc_info=True)
