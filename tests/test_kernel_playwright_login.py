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
    assert "collectValidationMessages" in ts
    assert ".ux-error-msg" in ts
    assert "validationGuidesRetry" in ts
    assert "please\\s+make\\s+sure" in ts
    assert "submitInCard" in ts
    assert "pressSequentially" in ts
    assert "hover" in ts


def test_run_playwright_login_seed_parses_dict_result() -> None:
    class Resp:
        result = {"ok": True, "step": "username_password_submit", "validation_messages": []}

    out = run_playwright_login_seed(
        playwright_execute=lambda bid, code="": Resp(),
        browser_id="b1",
        username="a",
        password="b",
    )
    assert out["ok"] is True
    assert out["validation_messages"] == []


def test_run_playwright_login_seed_normalizes_validation_messages() -> None:
    class Resp:
        result = {"ok": False, "step": "portal_validation", "validation_messages": ["  x  ", ""]}

    out = run_playwright_login_seed(
        playwright_execute=lambda bid, code="": Resp(),
        browser_id="b1",
        username="a",
        password="b",
    )
    assert out["ok"] is False
    assert out["validation_messages"] == ["x"]


def test_run_playwright_login_seed_parses_json_string_result() -> None:
    class Resp2:
        result = '{"ok":false,"step":"username_field","err":"x"}'

    out = run_playwright_login_seed(
        playwright_execute=lambda bid, code="": Resp2(),
        browser_id="b1",
        username="a",
        password="b",
    )
    assert out["ok"] is False
    assert out["step"] == "username_field"
    assert out["validation_messages"] == []
