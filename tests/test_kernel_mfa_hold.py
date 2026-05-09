"""Held Kernel browsers after MFA — endpoints stored for resume/live view."""

from claimpilot.kernel_mfa_hold import hold_browser_for_mfa, peek_held, pop_held


def test_hold_roundtrip_stores_endpoints() -> None:
    sid = "test_sess_abc"
    eps = {"browser_live_view_url": "https://example.com/live", "cdp_ws_url": "wss://example.com/cdp"}
    hold_browser_for_mfa(sid, object(), sid, (1280, 720), eps)
    got = peek_held(sid)
    assert got is not None
    assert got.endpoints == eps
    popped = pop_held(sid)
    assert popped is not None
    assert popped.endpoints == eps
    assert pop_held(sid) is None
