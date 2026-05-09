"""Kernel BenefitsCal dashboard helper (no live browser)."""

from __future__ import annotations

from claimpilot.kernel_playwright_dashboard import (
    APPLY_FOR_BENEFITS_URL,
    benefitscal_dashboard_apply_typescript,
)


def test_apply_url_constant_is_canonical_apply_for_benefits_landing() -> None:
    assert APPLY_FOR_BENEFITS_URL == "https://benefitscal.com/ApplyForBenefits/ABHLT"
    assert APPLY_FOR_BENEFITS_URL.startswith("https://benefitscal.com/")


def test_dashboard_typescript_clicks_continue_by_aria_label() -> None:
    src = benefitscal_dashboard_apply_typescript()
    assert 'Continue Apply For Benefits Flow' in src
    assert "continue_apply" in src
    assert "start a new application" in src.lower()


def test_dashboard_typescript_minimal_flow_markers() -> None:
    src = benefitscal_dashboard_apply_typescript()
    assert "already_in_apply" in src
    assert "still_on_dashboard" in src
    assert "not_dashboard" in src
    assert "ApplyForBenefits" in src
    assert "final_url" in src
    assert "navigated" in src
