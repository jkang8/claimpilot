"""BenefitsCal dashboard → Apply flow via Kernel ``playwright.execute``.

Straightforward sequence only: if already on ``/ApplyForBenefits/``, no-op; else wait for the
logged-in home, click **CONTINUE** (Finish Your Application) or **Start a new application**.
No ``goto`` normalization — that breaks BenefitsCal’s SPA session.
"""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger(__name__)

APPLY_FOR_BENEFITS_URL = "https://benefitscal.com/ApplyForBenefits/ABHLT"


def benefitscal_dashboard_apply_typescript(apply_url: str = APPLY_FOR_BENEFITS_URL) -> str:
    """Minimal TS: wait for home, click CONTINUE or Start new application."""

    _ = apply_url  # kept for API compatibility; no navigation uses it
    return r"""
const APPLY_RX = /\/ApplyForBenefits\//i;

async function snap() {
  let url = '';
  try { url = page.url(); } catch (_) {}
  let title = '';
  try { title = await page.title(); } catch (_) {}
  let h1 = '';
  try {
    const el = page.locator('h1').first();
    if ((await el.count()) > 0) h1 = (await el.innerText().catch(() => '')) || '';
  } catch (_) {}
  return { url, title, h1 };
}

let { url, title, h1 } = await snap();
if (APPLY_RX.test(url)) {
  return { ok: true, skipped: true, clicked: false, navigated: true, via: 'already_in_apply', final_url: url };
}

const hh = page.locator('#helpful_header').first();
if ((await hh.count()) > 0 && (await hh.isVisible().catch(() => false))) {
  return { ok: true, skipped: true, clicked: false, navigated: true, via: 'already_in_apply', final_url: url };
}
const bb = page.locator('#beginBtn').first();
if ((await bb.count()) > 0 && (await bb.isVisible().catch(() => false))) {
  return { ok: true, skipped: true, clicked: false, navigated: true, via: 'already_in_apply', final_url: url };
}

const onLoggedInHome = () =>
  /^\s*welcome,\s+\S/i.test(h1.trim()) ||
  /\/dashboard/i.test(url) ||
  /dashboard\s*\|\s*benefitscal/i.test(title);

const deadline = Date.now() + 28000;
while (Date.now() < deadline) {
  ({ url, title, h1 } = await snap());
  if (APPLY_RX.test(url)) {
    return { ok: true, skipped: true, clicked: false, navigated: true, via: 'already_in_apply', final_url: url };
  }
  if (onLoggedInHome()) break;
  await page.waitForTimeout(450);
}

({ url, title, h1 } = await snap());
if (APPLY_RX.test(url)) {
  return { ok: true, skipped: true, clicked: false, navigated: true, via: 'already_in_apply', final_url: url };
}
if (!onLoggedInHome()) {
  return { ok: true, skipped: true, clicked: false, navigated: false, via: 'not_dashboard', final_url: url };
}

let clickErr = '';

// 1) CONTINUE — stable BenefitsCal aria-label (Finish Your Application card).
const cont = page.locator('button[aria-label="Continue Apply For Benefits Flow"]');
try {
  await cont.waitFor({ state: 'visible', timeout: 22000 });
  await cont.scrollIntoViewIfNeeded().catch(() => {});
  await cont.click({ timeout: 12000 });
  await page.waitForTimeout(1200);
  url = page.url();
  if (APPLY_RX.test(url)) {
    return { ok: true, skipped: false, clicked: true, navigated: true, via: 'continue_apply', final_url: url, click_err: null };
  }
  await page.waitForFunction(() => /ApplyForBenefits/i.test(window.location.href), { timeout: 14000 }).catch(() => {});
  url = page.url();
  if (APPLY_RX.test(url)) {
    return { ok: true, skipped: false, clicked: true, navigated: true, via: 'continue_apply', final_url: url, click_err: null };
  }
} catch (e) {
  clickErr = String(e);
}

// 2) Start a new application (fresh apply card).
try {
  const link = page.getByRole('link', { name: /start a new application/i }).first();
  await link.waitFor({ state: 'visible', timeout: 12000 });
  await link.scrollIntoViewIfNeeded().catch(() => {});
  await link.click({ timeout: 12000 });
  await page.waitForTimeout(1200);
  url = page.url();
  if (APPLY_RX.test(url)) {
    return { ok: true, skipped: false, clicked: true, navigated: true, via: 'click', final_url: url, click_err: clickErr || null };
  }
  await page.waitForFunction(() => /ApplyForBenefits/i.test(window.location.href), { timeout: 14000 }).catch(() => {});
  url = page.url();
  if (APPLY_RX.test(url)) {
    return { ok: true, skipped: false, clicked: true, navigated: true, via: 'click', final_url: url, click_err: clickErr || null };
  }
} catch (e2) {
  clickErr = clickErr || String(e2);
}

url = page.url();
if (APPLY_RX.test(url)) {
  return { ok: true, skipped: false, clicked: true, navigated: true, via: 'landed_apply', final_url: url, click_err: clickErr || null };
}
return {
  ok: true,
  skipped: true,
  clicked: false,
  navigated: false,
  via: 'still_on_dashboard',
  final_url: url,
  click_err: clickErr || null,
};
"""


def run_playwright_apply_for_benefits_from_dashboard(
    *,
    playwright_execute: Any,
    browser_id: str,
    apply_url: str = APPLY_FOR_BENEFITS_URL,
) -> dict[str, Any]:
    """Best-effort hand-off from dashboard into the Apply for Benefits flow."""

    code = benefitscal_dashboard_apply_typescript(apply_url=apply_url)
    try:
        resp = playwright_execute(browser_id, code=code)
    except Exception as e:  # noqa: BLE001
        log.warning("dashboard apply API error: %s", e, exc_info=True)
        return {
            "ok": False,
            "skipped": False,
            "clicked": False,
            "navigated": False,
            "via": "api_error",
            "err": str(e)[:500],
        }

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
