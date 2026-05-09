from types import SimpleNamespace

from claimpilot.contracts import RunResult
from claimpilot.simulate_cua import simulated_demo_run
from claimpilot.trace_build import TraceTimeline, describe_cua_action, trace_action_row
from claimpilot.ui_payloads import run_result_ui, trace_from_step_events


def test_describe_click_with_coords() -> None:
    g, ref = describe_cua_action(SimpleNamespace(type="click", x=420, y=310, button="left"))
    assert "Click" in g
    assert "420" in ref and "310" in ref


def test_trace_from_step_events_uses_descriptions() -> None:
    rows = trace_from_step_events(["2:screenshot"])
    assert len(rows) == 1
    assert rows[0]["action"] == "screenshot"
    assert "Screenshot" in rows[0]["goal"] or "screenshot" in rows[0]["goal"].lower()


def test_run_result_ui_prefers_trace_events() -> None:
    rr = RunResult(
        step_count=0,
        stopped_because="dry_run_preview",
        fields_touched={},
        questions_for_user=[],
        step_events=["1:noop"],
        trace_events=[
            trace_action_row(
                step_id=7,
                ts_iso=TraceTimeline().peek_ts(),
                goal="Test action",
                action="noop",
                target_ref="x",
                duration_ms=42,
                triggers_fired=[],
            )
        ],
    )
    ui = run_result_ui(rr=rr, brief_id="b", run_id="r")
    assert ui["trace"][0]["goal"] == "Test action"
    assert ui["trace"][0]["step_id"] == 7


def test_simulated_run_has_budget_trace_row() -> None:
    rr = simulated_demo_run(embed_page_url="https://example.test/embed")
    assert len(rr.trace_events) == 4
    kinds = {e["kind"] for e in rr.trace_events}
    assert kinds == {"action", "budget"}
    assert rr.trace_events[-1]["counter_name"] == "max_steps"
