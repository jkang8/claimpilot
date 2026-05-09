"""Deterministic offline "browser run" for UI / e2e when Lightcone credentials are unavailable."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

from claimpilot.contracts import RunResult
from claimpilot.trace_build import (
    TraceTimeline,
    describe_cua_action,
    trace_action_row,
    trace_budget_row,
)


def _simulated_actions(embed_page_url: str) -> list[SimpleNamespace]:
    return [
        SimpleNamespace(type="navigate", url=embed_page_url),
        SimpleNamespace(type="screenshot"),
        SimpleNamespace(type="done"),
    ]


def _sim_trace(embed_page_url: str) -> list[dict]:
    tl = TraceTimeline()
    durations = (140, 90, 35)
    steps = _simulated_actions(embed_page_url)
    rows: list[dict] = []
    for i, sn in enumerate(steps, start=1):
        goal, target_ref = describe_cua_action(sn)
        slug = str(getattr(sn, "type", "?"))
        rows.append(
            trace_action_row(
                step_id=i,
                ts_iso=tl.peek_ts(),
                goal=goal,
                action=slug,
                target_ref=target_ref,
                duration_ms=durations[i - 1],
                triggers_fired=[],
            )
        )
        tl.advance(durations[i - 1])

    exhausted = False
    step_count = len(steps)
    rows.append(
        trace_budget_row(
            step_id=step_count,
            ts_iso=tl.peek_ts(),
            counter_name="max_steps",
            value=step_count,
            exhausted=exhausted,
        )
    )
    tl.advance(0, gap_ms=40)
    return rows


def simulated_demo_run(
    *,
    embed_page_url: str,
) -> RunResult:
    """Returns a plausible RunResult for dashboard demo (iframe + typed trace rows)."""

    sid = f"sim_{uuid.uuid4().hex[:12]}"
    trace = _sim_trace(embed_page_url)
    return RunResult(
        step_count=3,
        stopped_because="simulated_demo",
        fields_touched={"sim_step_navigate": "entry", "sim_step_capture": "viewport"},
        questions_for_user=[],
        session_id=sid,
        session_endpoints={
            "browser_live_view_url": embed_page_url,
            "cdp_ws_url": f"wss://simulate.local/session/{sid}",
        },
        step_events=["1:navigate", "2:screenshot", "3:done"],
        trace_events=trace,
    )
