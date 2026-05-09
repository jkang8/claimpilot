"""Unit tests for BenefitsCal MFA helpers (no Kernel network)."""

from __future__ import annotations

from claimpilot.contracts import RunResult
from claimpilot.kernel_playwright_mfa import benefitscal_email_mfa_submit_typescript
from claimpilot.ui_payloads import normalize_stopped, stopped_detail


def test_normalize_mfa_email_code_required_maps_to_ui() -> None:
    rr = RunResult(
        step_count=2,
        stopped_because="mfa_email_code_required",
        fields_touched={},
        questions_for_user=["BenefitsCal is asking for the 6-digit email verification code (MFA)."],
    )
    assert normalize_stopped(rr) == "needs_user_input"


def test_mfa_submit_typescript_waits_for_otp_field_to_hide() -> None:
    src = benefitscal_email_mfa_submit_typescript("123456")
    assert "#securityQ" in src
    assert "isVisible" in src
    assert "mfa_submitted" in src


def test_stopped_detail_mfa_branch() -> None:
    rr = RunResult(
        step_count=0,
        stopped_because="mfa_email_code_required",
        fields_touched={},
        questions_for_user=["x"],
    )
    assert "MFA" in stopped_detail(rr) or "verification" in stopped_detail(rr).lower()
