"""BenefitsCal post-login **Use Terms** gate — click ``I ACCEPT`` via Kernel ``playwright.execute``.

When the interstitial is **not** shown (e.g. session goes straight to the dashboard), the script
returns ``{ ok: true, skipped: true }`` and does nothing. A failed click after detection still
returns ``ok: true`` with ``skipped: true`` so the CUA loop never blocks on this optional step.
"""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger(__name__)


def benefitscal_accept_terms_typescript() -> str:
    """If the Use Terms interstitial is shown, click **I ACCEPT**; otherwise no-op (dashboard-safe).

    Polls for up to ~12s for the post-login chain to settle into either Terms or Dashboard
    so we don't race the React-router redirect after MFA submit.
    """

    return r"""
const TERMS_TITLE = /use\s*terms/i;
const TERMS_H1 = /(?:do\s+you\s+agree\s+with\s+our\s+terms|terms\s+of\s+use)/i;
const DASHBOARD_TITLE = /dashboard\s*\|\s*benefitscal/i;
const DASHBOARD_URL = /\/dashboard(\/|$|\?)/i;
const APPLY_URL = /\/ApplyForBenefits\//i;

function pathnameNorm(u) {
  try {
    return new URL(u).pathname.replace(/\/+$/, '') || '/';
  } catch (_) {
    return '';
  }
}
function looksLoggedInHome(snap) {
  return (
    pathnameNorm(snap.url) === '/' &&
    /^\s*welcome,\s+\S/i.test(String(snap.h1 || '').trim())
  );
}

async function snapshot() {
  let title = '';
  try { title = await page.title(); } catch (_) {}
  let h1 = '';
  try {
    const h = page.locator('h1').first();
    if ((await h.count()) > 0) {
      h1 = (await h.innerText().catch(() => '')) || '';
    }
  } catch (_) {}
  let url = '';
  try { url = page.url(); } catch (_) {}
  return { title, h1, url };
}

// Poll for the post-MFA chain to settle (Terms or Dashboard or already in apply flow).
// BenefitsCal can take several seconds to swap routes after the OTP submit.
let snap = await snapshot();
const t0 = Date.now();
while (Date.now() - t0 < 12000) {
  if (TERMS_TITLE.test(snap.title) || TERMS_H1.test(snap.h1)) break;
  if (DASHBOARD_TITLE.test(snap.title) || DASHBOARD_URL.test(snap.url)) break;
  if (looksLoggedInHome(snap)) break;
  if (APPLY_URL.test(snap.url)) break;
  await page.waitForTimeout(500);
  snap = await snapshot();
}

const looksTerms =
  TERMS_TITLE.test(snap.title) ||
  /\bdo\s+you\s+agree\s+with\s+our\s+terms\b/i.test(snap.h1) ||
  (/\bterms\s+of\s+use\b/i.test(snap.h1) && /\bagree\b/i.test(snap.h1));
if (!looksTerms) {
  return { ok: true, skipped: true, accepted: false, reason: 'not_terms_screen', url: snap.url };
}
const byRole = page.getByRole('button', { name: /I\s*ACCEPT/i });
let btn = byRole.first();
if ((await byRole.count()) === 0) {
  btn = page.locator('button.ux-btn-primary').filter({ hasText: /I\s*ACCEPT/i }).first();
}
if ((await btn.count()) === 0) {
  return { ok: true, skipped: true, accepted: false, reason: 'no_accept_button' };
}
try {
  await btn.waitFor({ state: 'visible', timeout: 8000 });
  await btn.scrollIntoViewIfNeeded().catch(() => {});
  await btn.click({ timeout: 12000 });
} catch (e) {
  return { ok: true, skipped: true, accepted: false, reason: 'click_failed', err: String(e) };
}
// Wait for the post-Terms route to actually settle (dashboard or apply flow), so the
// next gate (dashboard) doesn't race the SPA redirect.
const t1 = Date.now();
while (Date.now() - t1 < 10000) {
  const s = await snapshot();
  if (DASHBOARD_TITLE.test(s.title) || DASHBOARD_URL.test(s.url)) break;
  if (looksLoggedInHome(s)) break;
  if (APPLY_URL.test(s.url)) break;
  await page.waitForTimeout(400);
}
return { ok: true, skipped: false, accepted: true, url: page.url() };
"""


def run_playwright_accept_benefitscal_terms(
    *,
    playwright_execute: Any,
    browser_id: str,
) -> dict[str, Any]:
    """Best-effort **I ACCEPT**; returns ``skipped`` when not on that screen or click could not complete."""

    code = benefitscal_accept_terms_typescript()
    try:
        resp = playwright_execute(browser_id, code=code)
    except Exception as e:  # noqa: BLE001
        log.warning("terms accept API error: %s", e, exc_info=True)
        return {"ok": False, "skipped": False, "accepted": False, "err": str(e)[:500]}

    raw: Any = getattr(resp, "result", None)
    if raw is None and hasattr(resp, "model_dump"):
        try:
            dumped = resp.model_dump(mode="python")
            raw = dumped.get("result") if isinstance(dumped, dict) else None
        except Exception:  # noqa: BLE001
            raw = None

    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {"ok": False, "err": raw[:300]}
        except json.JSONDecodeError:
            return {"ok": False, "err": raw[:300]}
    return {"ok": False, "err": repr(raw)[:200]}
