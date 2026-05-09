"""Structured trace rows consumed by ``src/types.ts`` (TraceEvent mirror)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any


def iso_z(dt: datetime) -> str:
    """UTC ISO8601 with ``Z`` suffix (matches frontend mock traces)."""

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.isoformat().replace("+00:00", "Z")


def new_event_id() -> str:
    return f"evt_{uuid.uuid4().hex[:10]}"


class TraceTimeline:
    """Monotonic fake wall clock for dashboard ordering (milliseconds resolution)."""

    __slots__ = ("_base", "_cum_ms")

    def __init__(self, base: datetime | None = None) -> None:
        self._base = (base or datetime.now(UTC)).replace(microsecond=0)
        self._cum_ms = 0

    def peek_ts(self) -> str:
        return iso_z(self._base + timedelta(milliseconds=self._cum_ms))

    def advance(self, duration_ms: int, *, gap_ms: int = 80) -> None:
        self._cum_ms += max(0, duration_ms) + max(0, gap_ms)


def _aget(action: object, key: str) -> Any:
    if isinstance(action, dict):
        return action.get(key)
    return getattr(action, key, None)


def describe_cua_action(action: object) -> tuple[str, str]:
    """Human-facing (goal, target_ref) from a computer_call.action object or dict."""

    typ = _aget(action, "type")
    slug = str(typ) if typ is not None else "?"

    if slug == "navigate":
        url = str(_aget(action, "url") or "").strip()
        clip = url if len(url) <= 240 else url[:237] + "…"
        return ("Navigate browser", clip or "(missing url)")
    if slug == "click":
        x_raw, y_raw = _aget(action, "x"), _aget(action, "y")
        try:
            coords = (int(x_raw), int(y_raw))
        except (TypeError, ValueError):
            coords = (x_raw, y_raw)
        btn = (_aget(action, "button") or "left")
        btn_s = str(btn).lower()
        return ("Click at viewport coordinates", f"{coords} ({btn_s})")
    if slug == "double_click":
        x_raw, y_raw = _aget(action, "x"), _aget(action, "y")
        try:
            coords = (int(x_raw), int(y_raw))
        except (TypeError, ValueError):
            coords = (x_raw, y_raw)
        return ("Double-click at viewport coordinates", str(coords))
    if slug == "type":
        text = str(_aget(action, "text") or "")
        if len(text) > 32:
            return ("Keyboard text entry", f"{text[:20]}… ({len(text)} chars)")
        return ("Keyboard text entry", text or "(empty)")
    if slug == "keypress":
        keys = _aget(action, "keys") or ()
        flat = repr(keys)
        clip = flat if len(flat) <= 200 else flat[:197] + "…"
        return ("Key chord / shortcut", clip)
    if slug == "scroll":
        dx = _aget(action, "scroll_x") or 0
        dy = _aget(action, "scroll_y") or 0
        try:
            dxi, dyi = int(dx), int(dy)
        except (TypeError, ValueError):
            return ("Scroll viewport", f"dx={dx!r}, dy={dy!r}")
        return ("Scroll viewport", f"dx={dxi}, dy={dyi}")
    if slug == "drag":
        path = _aget(action, "path") or []
        ln = len(path) if hasattr(path, "__len__") else 0
        return ("Drag path", f"{ln} waypoint(s)")
    if slug == "move":
        return ("Mouse move", "(ignored downstream; model may retry with click)")
    if slug == "screenshot":
        return ("Capture screenshot (model)", "(no coordinates)")
    if slug == "wait":
        return ("Wait", "")
    if slug == "point_and_type":
        x_raw, y_raw = _aget(action, "x"), _aget(action, "y")
        text = str(_aget(action, "text") or "")
        snippet = text if len(text) <= 28 else text[:26] + "…"
        return ("Click coordinates then type", f"({x_raw},{y_raw}) then {snippet!r}")
    if slug == "mouse_down":
        x_raw, y_raw = _aget(action, "x"), _aget(action, "y")
        return ("Mouse down", str((x_raw, y_raw)))
    if slug == "mouse_up":
        x_raw, y_raw = _aget(action, "x"), _aget(action, "y")
        return ("Mouse up", str((x_raw, y_raw)))
    if slug == "key_down":
        return ("Key down sequence", repr(_aget(action, "keys") or ()))
    if slug == "key_up":
        return ("Key up sequence", repr(_aget(action, "keys") or ()))
    if slug in ("terminate", "answer", "done"):
        tail = ""
        stat = _aget(action, "status")
        msg = (
            _aget(action, "message")
            or _aget(action, "text")
            or _aget(action, "result")
        )
        if stat:
            tail += str(stat)[:160]
        if msg:
            if tail:
                tail += "; "
            tail += str(msg)[:200]
        labels = {"terminate": "Model terminate signal", "answer": "Answer", "done": "Done"}
        return (labels.get(slug, slug), tail or slug)
    return (f"Computer-use action ({slug})", repr(action)[:200])


def trace_action_row(
    *,
    step_id: int,
    ts_iso: str,
    goal: str,
    action: str,
    target_ref: str,
    duration_ms: int,
    triggers_fired: list[str],
) -> dict[str, Any]:
    safe_ms = max(1, duration_ms)
    out: dict[str, Any] = {
        "event_id": new_event_id(),
        "step_id": step_id,
        "ts": ts_iso,
        "kind": "action",
        "goal": goal,
        "action": action,
        "target_ref": target_ref[:500],
        "duration_ms": safe_ms,
        "triggers_fired": triggers_fired,
    }
    return out


def max_trace_step_id(events: list[dict[str, Any]]) -> int:
    m = 0
    for e in events:
        sid = e.get("step_id")
        if isinstance(sid, int) and sid > m:
            m = sid
    return m


def trace_budget_row(
    *,
    step_id: int,
    ts_iso: str,
    counter_name: str,
    value: int,
    exhausted: bool,
) -> dict[str, Any]:
    return {
        "event_id": new_event_id(),
        "step_id": step_id,
        "ts": ts_iso,
        "kind": "budget",
        "counter_name": counter_name,
        "value": value,
        "exhausted": exhausted,
    }
