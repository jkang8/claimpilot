"""BenefitsCal post-login **Dashboard** gate — click the **Apply for Benefits** card's
``Start a new application`` link via Kernel ``playwright.execute``.

When the dashboard is **not** shown (e.g. still on terms / MFA / application flow), the script
returns ``{ ok: true, skipped: true }`` and does nothing. A failed click after detection still
returns ``ok: true`` with ``skipped: true`` so the CUA loop never blocks on this optional step.

Detection is narrow on purpose: we require either the dashboard ``<title>`` *and* the welcome
hero ``<h1>``, plus the ``Apply for Benefits`` todo card heading, before clicking. This avoids
mis-clicking the visually similar entries inside other React routes.
"""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger(__name__)


def benefitscal_dashboard_apply_typescript() -> str:
    """If the BenefitsCal dashboard is shown, click **Start a new application**; else no-op."""

    return r"""
await page.waitForTimeout(500);
let title = '';
try {
  title = await page.title();
} catch (_) {
  title = '';
}
let h1 = '';
try {
  const h = page.locator('h1').first();
  if ((await h.count()) > 0) {
    h1 = (await h.innerText().catch(() => '')) || '';
  }
} catch (_) {
  h1 = '';
}
// Narrow heuristics: dashboard title is "Dashboard | BenefitsCal …" and hero h1 is
// "Welcome, <name>". Either signal alone is enough; require at least one to avoid
// false positives on other authenticated pages.
const t = title.toLowerCase();
const looksDashboard =
  /dashboard\s*\|\s*benefitscal/.test(t) ||
  /^\s*welcome,\s+\S/i.test(h1.trim());
if (!looksDashboard) {
  return { ok: true, skipped: true, clicked: false, reason: 'not_dashboard' };
}
// Scope the click to the "Apply for Benefits" todo card so we don't accidentally click
// the "Link to an Existing Case" or "Anything else" rows that share similar markup.
const card = page.locator('div.ux-card.todo-card').filter({
  has: page.getByRole('heading', { name: /^\s*Apply for Benefits\s*$/i }),
}).first();
if ((await card.count()) === 0) {
  return { ok: true, skipped: true, clicked: false, reason: 'no_apply_card' };
}
const link = card.getByRole('link', { name: /start a new application/i }).first();
if ((await link.count()) === 0) {
  return { ok: true, skipped: true, clicked: false, reason: 'no_start_link' };
}
try {
  await link.waitFor({ state: 'visible', timeout: 8000 });
  await link.scrollIntoViewIfNeeded().catch(() => {});
  await link.click({ timeout: 12000 });
} catch (e) {
  // Optional gate: never fail the outer loop — operator or CUA can continue.
  return { ok: true, skipped: true, clicked: false, reason: 'click_failed', err: String(e) };
}
await page.waitForTimeout(1500);
return { ok: true, skipped: false, clicked: true };
"""


def run_playwright_apply_for_benefits_from_dashboard(
    *,
    playwright_execute: Any,
    browser_id: str,
) -> dict[str, Any]:
    """Best-effort **Start a new application** click.

    Returns ``skipped`` when not on the dashboard, when the Apply card / link is
    missing, or when the click attempt fails after detection.
    """

    code = benefitscal_dashboard_apply_typescript()
    try:
        resp = playwright_execute(browser_id, code=code)
    except Exception as e:  # noqa: BLE001
        log.warning("dashboard apply API error: %s", e, exc_info=True)
        return {"ok": False, "skipped": False, "clicked": False, "err": str(e)[:500]}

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
