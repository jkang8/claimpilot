"""Lightcone cloud browser + Responses API computer-use loop (Northstar executor)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from tzafon import ComputerSession, Lightcone

from claimpilot.brief import render_cua_user_text
from claimpilot.contracts import AgentBrief, RunResult
from claimpilot.safety import normalize_fragments, url_matches_blocked_fragments

log = logging.getLogger(__name__)

Viewport = tuple[int, int]
DISPLAY_WIDTH = 1280
DISPLAY_HEIGHT = 720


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


def _tool_spec(viewport: Viewport, *, environment: str) -> dict[str, Any]:
    w, h = viewport
    return {
        "type": "computer_use",
        "display_width": w,
        "display_height": h,
        "environment": environment,
    }


def _find_computer_call(response: Any) -> Any | None:
    outputs = getattr(response, "output", None) or []
    for item in outputs:
        t = getattr(item, "type", None)
        if t == "computer_call":
            return item
        if isinstance(item, dict) and item.get("type") == "computer_call":
            return item
    return None


def _log_assistant_messages(response: Any) -> None:
    for item in getattr(response, "output", None) or []:
        if getattr(item, "type", None) != "message":
            continue
        for block in getattr(item, "content", None) or []:
            txt = getattr(block, "text", None)
            if txt:
                log.info("Northstar says: %s", txt.strip())


def northstar_assistant_text_chunks(
    response: Any,
    *,
    max_chunks: int = 4,
    max_chars: int = 900,
) -> list[str]:
    """Plain-text from assistant ``message`` items (shown in UI when there is no computer_call)."""

    chunks: list[str] = []
    for item in getattr(response, "output", None) or []:
        itype = getattr(item, "type", None)
        content = getattr(item, "content", None)
        if isinstance(item, dict):
            itype = item.get("type", itype)
            content = item.get("content", content)
        if itype != "message":
            continue
        for block in content or []:
            if isinstance(block, dict):
                txt = block.get("text") or ""
            else:
                txt = getattr(block, "text", None) or ""
            stripped = txt.strip()
            if not stripped:
                continue
            if len(stripped) > max_chars:
                stripped = stripped[: max_chars - 1] + "…"
            chunks.append(stripped)
            if len(chunks) >= max_chunks:
                return chunks
    return chunks


def no_computer_call_questions(response: Any) -> list[str]:
    """Human-facing lines when Northstar omitted a ``computer_call``."""

    prelude = (
        "Northstar did not return a browser/computer_use action this turn "
        "(no computer_call in the API response)."
    )
    excerpts = northstar_assistant_text_chunks(response)
    if excerpts:
        return [prelude, *excerpts]
    prelude += " There was no assistant text block on this response."
    prelude += (
        " Check server stdout for prior ‘Northstar says:’ logs, "
        "or enable verbose Responses logging."
    )
    return [prelude]


def run_browser_cua_loop(
    client: Lightcone,
    brief: AgentBrief,
    *,
    entry_url_override: str | None = None,
    max_steps: int = 60,
    model: str = "tzafon.northstar-cua-fast",
    viewport: Viewport | None = None,
    emit: Callable[[str], None] | None = None,
    kernel_api_key: str | None = None,
) -> RunResult:
    """Run CUA: Kernel browser when ``KERNEL_API_KEY`` is configured, else Lightcone hosted."""

    vw, vh = viewport or (DISPLAY_WIDTH, DISPLAY_HEIGHT)
    blocked = normalize_fragments(brief.blocked_url_fragments)

    emit = emit or log.info

    kk = (kernel_api_key or "").strip()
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
        )

    steps = 0
    step_log: list[str] = []
    touched: dict[str, str] = {}
    last_session_id: str | None = None
    last_session_eps: dict[str, str] | None = None

    emit("starting Lightcone browser + CUA loop")

    instructions = render_cua_user_text(brief)
    environment = "browser"
    tools = [_tool_spec((vw, vh), environment=environment)]

    try:
        with client.computer.create(kind="browser") as computer:
            computer.set_viewport(vw, vh, scale_factor=1.0)
            last_session_id = computer.id
            last_session_eps = dict(computer.retrieve().endpoints or {})

            def finish(
                *,
                step_count: int,
                stopped_because: str,
                fields_touched: dict[str, str],
                questions_for_user: list[str],
                raw_log_path: str | None = None,
            ) -> RunResult:
                eps = dict(last_session_eps) if last_session_eps else {}
                return RunResult(
                    step_count=step_count,
                    stopped_because=stopped_because,
                    fields_touched=fields_touched,
                    questions_for_user=questions_for_user,
                    raw_log_path=raw_log_path,
                    session_id=last_session_id,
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
                computer.navigate(entry_url)

            screenshot = computer.screenshot()
            screenshot_url = computer.get_screenshot_url(screenshot)

            response = client.responses.create(
                model=model,
                input=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "input_text", "text": instructions},
                            {"type": "input_image", "image_url": screenshot_url, "detail": "auto"},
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
                    stop = execute_computer_action(computer, action)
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
                    snippet = getattr(action, "text", "")
                    clipped = snippet[:80] + "…" if len(snippet) > 80 else snippet
                    touched[f"type_step_{steps}"] = clipped

                if stop:
                    return finish(
                        step_count=steps,
                        stopped_because=stop,
                        fields_touched=touched.copy(),
                        questions_for_user=[],
                    )

                computer.wait(1.0)
                screenshot_after = computer.screenshot()
                after_url = computer.get_screenshot_url(screenshot_after)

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
                                "detail": "auto",
                            },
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
        log.exception("CUA loop failed")
        msg = str(e)[:900]
        return RunResult(
            step_count=steps,
            stopped_because=f"fatal:{type(e).__name__}",
            fields_touched=touched.copy(),
            questions_for_user=[msg],
            session_id=last_session_id,
            session_endpoints=dict(last_session_eps) if last_session_eps else None,
            step_events=list(step_log),
        )
