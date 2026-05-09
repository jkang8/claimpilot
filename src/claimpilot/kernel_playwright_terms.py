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
    """If the Use Terms interstitial is shown, click **I ACCEPT**; otherwise no-op (dashboard-safe)."""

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
// Narrow heuristics: real interstitial uses title "Use Terms | …" and/or the consent h1.
// Avoid matching unrelated pages (e.g. dashboard) that only mention "terms" elsewhere.
const t = title.toLowerCase();
const looksTerms =
  /use\s*terms/.test(t) ||
  /\bdo\s+you\s+agree\s+with\s+our\s+terms\b/i.test(h1) ||
  (/\bterms\s+of\s+use\b/i.test(h1) && /\bagree\b/i.test(h1));
if (!looksTerms) {
  return { ok: true, skipped: true, accepted: false, reason: 'not_terms_screen' };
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
  // Optional gate: never fail the outer loop — operator or CUA can continue.
  return { ok: true, skipped: true, accepted: false, reason: 'click_failed', err: String(e) };
}
await page.waitForTimeout(1500);
return { ok: true, skipped: false, accepted: true };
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
