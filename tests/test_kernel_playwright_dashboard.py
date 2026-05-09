"""Kernel BenefitsCal dashboard helper (no live browser)."""

from __future__ import annotations

from claimpilot.kernel_playwright_dashboard import (
    APPLY_FOR_BENEFITS_URL,
    benefitscal_dashboard_apply_typescript,
)


def test_apply_url_constant_is_canonical_apply_for_benefits_landing() -> None:
    assert APPLY_FOR_BENEFITS_URL == "https://benefitscal.com/ApplyForBenefits/ABHLT"
    assert APPLY_FOR_BENEFITS_URL.startswith("https://benefitscal.com/")


def test_dashboard_typescript_handles_finish_your_application_continue() -> None:
    src = benefitscal_dashboard_apply_typescript()
    assert "finish" in src.lower() and "your" in src.lower() and "application" in src.lower()
    assert "continue_apply" in src
    assert "continue apply for benefits flow" in src.lower()


def test_dashboard_typescript_supports_skip_goto_and_bounce_detection() -> None:
    src_skip = benefitscal_dashboard_apply_typescript(skip_goto_fallback=True)
    assert "SKIP_GOTO_FALLBACK" in src_skip and "true" in src_skip
    src_full = benefitscal_dashboard_apply_typescript(skip_goto_fallback=False)
    assert "SKIP_GOTO_FALLBACK" in src_full and "false" in src_full
    assert "goto_rejected_back_to_dashboard" in src_full
    assert "skip_goto_still_on_dashboard" in src_full


def test_dashboard_typescript_mentions_apply_link_and_dashboard_heuristics() -> None:
    src = benefitscal_dashboard_apply_typescript()
    # Card-scoped click target.
    assert "Start a new application" in src or "start a new application" in src.lower()
    assert "Apply for Benefits" in src
    # Dashboard detection signals (title/h1/url).
    assert "dashboard" in src.lower()
    assert "Welcome" in src or "welcome" in src.lower()
    # Skip path identifiers.
    assert "not_dashboard" in src
    # Click → wait → goto fallback contract.
    assert "waitForURL" in src
    assert "goto_fallback" in src
    assert APPLY_FOR_BENEFITS_URL in src
    # Result contract — fields the cua_loop emit + api/main.py consume.
    assert "final_url" in src
    assert "navigated" in src
    assert "via" in src
    # Never raises out of the loop.
    assert "ok: true" in src


def test_dashboard_typescript_accepts_custom_apply_url_for_overrides() -> None:
    custom = "https://benefitscal.com/Public/program-search/PSPRG?lang=en"
    src = benefitscal_dashboard_apply_typescript(apply_url=custom)
    assert custom in src
    # Default constant should not also leak in when an override is supplied.
    assert APPLY_FOR_BENEFITS_URL not in src


def test_dashboard_typescript_polls_for_render_and_handles_already_in_apply() -> None:
    src = benefitscal_dashboard_apply_typescript()
    # Polls for the dashboard render so we don't race the post-MFA SPA redirect.
    assert "snapshot" in src and "haveDashboardCard" in src
    # Detects when we're already on /ApplyForBenefits/* (no work to do).
    assert "already_in_apply" in src
    # Goto fallback retries with a second waitUntil strategy if the first hangs.
    assert "domcontentloaded" in src and "'load'" in src


def test_dashboard_typescript_treats_logged_in_home_path_as_dashboard_shell() -> None:
    """BenefitsCal often serves the welcome + todo cards at ``/``, not only ``/Dashboard``."""
    src = benefitscal_dashboard_apply_typescript()
    assert "pathnameNorm" in src
    assert "stillOnDashboardOrHomeUrl" in src
    assert "p === '/'" in src


def test_dashboard_typescript_skips_handoff_when_apply_intro_dom_visible() -> None:
    """Avoid goto/click when Helpful Tips / overview mount nodes are visible (CUA runs every step)."""
    src = benefitscal_dashboard_apply_typescript()
    assert "#helpful_header" in src
    assert "#beginBtn" in src
    assert "isVisible" in src
