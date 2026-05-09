"""BenefitsCal apply interstitial helper (no live browser)."""

from __future__ import annotations

from claimpilot.kernel_playwright_apply_interstitial import (
    benefitscal_apply_interstitial_typescript,
)


def test_apply_interstitial_typescript_targets_begin_and_bottom_next() -> None:
    src = benefitscal_apply_interstitial_typescript()
    assert "ApplyForBenefits" in src and "APPLY_RX" in src
    assert "#beginBtn" in src and "BEGIN" in src
    assert "common_continue" in src and "wcmkey=\"common_continue\"" in src
    assert "ux-btn-group-nxt-summary" in src and '[mode="primary"]' in src
    assert "helpful_header" in src
    assert "not_apply_flow" in src
    assert "overview_begin" in src and "helpful_next" in src
    assert "lang_prefs_english" in src and "lang_prefs_next" in src
    assert "#primarylang" in src and "#spokenlang" in src and "#applang" in src
