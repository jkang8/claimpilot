"""Kernel BenefitsCal dashboard helper (no live browser)."""

from __future__ import annotations

from claimpilot.kernel_playwright_dashboard import (
    benefitscal_dashboard_apply_typescript,
)


def test_dashboard_typescript_mentions_apply_link_and_dashboard_heuristics() -> None:
    src = benefitscal_dashboard_apply_typescript()
    assert "Start a new application" in src or "start a new application" in src.lower()
    assert "Apply for Benefits" in src
    assert "dashboard" in src.lower()
    assert "not_dashboard" in src
    assert "no_apply_card" in src and "no_start_link" in src
    assert "click_failed" in src and "ok: true" in src
