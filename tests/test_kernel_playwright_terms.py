"""Kernel BenefitsCal terms helper (no live browser)."""

from __future__ import annotations

from claimpilot.kernel_playwright_terms import benefitscal_accept_terms_typescript


def test_terms_typescript_mentions_accept_and_title_heuristics() -> None:
    src = benefitscal_accept_terms_typescript()
    assert "I ACCEPT" in src or "ACCEPT" in src
    assert "use" in src.lower() and "terms" in src.lower()
    assert "not_terms_screen" in src
    assert "click_failed" in src and "ok: true" in src
