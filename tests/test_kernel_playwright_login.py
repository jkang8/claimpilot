"""Unit tests for Kernel Playwright login seed (no live browser)."""

from claimpilot.kernel_playwright_login import (
    benefitscal_login_seed_typescript,
    run_playwright_login_seed,
)


def test_benefitscal_ts_targets_lift_ux_selectors() -> None:
    ts = benefitscal_login_seed_typescript("user@test.com", "pw")
    assert 'input[model="userID"]' in ts
    assert 'input[model="password"]' in ts
    assert "button#login" in ts
    assert ".ux-login-card" in ts


def test_run_playwright_login_seed_parses_dict_result() -> None:
    class Resp:
        result = {"ok": True, "step": "filled_and_submitted"}

    out = run_playwright_login_seed(
        playwright_execute=lambda bid, code="": Resp(),
        browser_id="b1",
        username="a",
        password="b",
    )
    assert out["ok"] is True


def test_run_playwright_login_seed_parses_json_string_result() -> None:
    class Resp2:
        result = '{"ok":false,"step":"email_userid","err":"x"}'

    out = run_playwright_login_seed(
        playwright_execute=lambda bid, code="": Resp2(),
        browser_id="b1",
        username="a",
        password="b",
    )
    assert out["ok"] is False
    assert out["step"] == "email_userid"
