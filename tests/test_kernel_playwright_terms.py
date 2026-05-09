"""Kernel BenefitsCal terms helper (no live browser)."""

from __future__ import annotations

from claimpilot.kernel_playwright_terms import benefitscal_accept_terms_typescript


def test_terms_typescript_mentions_accept_and_title_heuristics() -> None:
    src = benefitscal_accept_terms_typescript()
    assert "I ACCEPT" in src or "ACCEPT" in src
    assert "use" in src.lower() and "terms" in src.lower()
    assert "not_terms_screen" in src
    assert "click_failed" in src and "ok: true" in src


def test_terms_typescript_polls_post_mfa_for_terms_or_dashboard() -> None:
    """After OTP submit the SPA can take several seconds to render Terms or skip
    straight to Dashboard; the helper must poll instead of one-shotting."""

    src = benefitscal_accept_terms_typescript()
    assert "snapshot" in src
    # Polls for either Terms or Dashboard before deciding skipped/accepted.
    assert "DASHBOARD_TITLE" in src and "DASHBOARD_URL" in src
    # Logged-in home is often ``/`` with Welcome h1 — same as dashboard gate heuristics.
    assert "looksLoggedInHome" in src
    # After accept, waits for the dashboard route to actually settle.
    assert src.count("Date.now()") >= 2
