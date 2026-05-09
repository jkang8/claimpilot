"""BenefitsCal post-login **Dashboard** gate — drive the user from the dashboard into the
**Apply for Benefits** flow via Kernel ``playwright.execute``.

When the dashboard is **not** shown (e.g. still on terms / MFA / inside the application
flow), the script returns ``{ ok: true, skipped: true }`` and does nothing.

When the dashboard is shown we want a *deterministic* hand-off into the application
experience, not just a hopeful click. The ``Start a new application`` link in the
**Apply for Benefits** todo card has ``href="/"`` (the SPA intercepts it via React
Router), so a stalled / re-rendered card can leave the click as a no-op. We therefore:

1. Click the card link.
2. Wait briefly for the URL to leave the dashboard.
3. If we're still on the dashboard, force ``page.goto`` to the canonical
   ``ApplyForBenefits`` landing URL so the demo always lands on the application flow.

A failed click after detection still resolves with ``ok: true`` so the CUA loop never
blocks on this optional step.
"""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger(__name__)

# Canonical "Apply for Benefits" landing on BenefitsCal (React-router fallback target).
# The dashboard's ``Start a new application`` card link has ``href="/"`` which only
# works when the SPA click handler fires; this URL is the deterministic deep link.
APPLY_FOR_BENEFITS_URL = "https://benefitscal.com/ApplyForBenefits/ABHLT"


def benefitscal_dashboard_apply_typescript(
    apply_url: str = APPLY_FOR_BENEFITS_URL,
) -> str:
    """If the BenefitsCal dashboard is shown, click **Start a new application**; else no-op.

    Falls back to ``page.goto(apply_url)`` if the click does not navigate off the
    dashboard within the wait budget.
    """

    apply_url_lit = json.dumps(apply_url)
    return rf"""
await page.waitForTimeout(500);
let title = '';
try {{
  title = await page.title();
}} catch (_) {{
  title = '';
}}
let h1 = '';
try {{
  const h = page.locator('h1').first();
  if ((await h.count()) > 0) {{
    h1 = (await h.innerText().catch(() => '')) || '';
  }}
}} catch (_) {{
  h1 = '';
}}
// Narrow heuristics: dashboard title is "Dashboard | BenefitsCal …" and hero h1 is
// "Welcome, <name>". Either signal alone is enough; require at least one to avoid
// false positives on other authenticated pages.
const t = title.toLowerCase();
const startUrl = page.url();
const looksDashboard =
  /dashboard\s*\|\s*benefitscal/.test(t) ||
  /^\s*welcome,\s+\S/i.test(h1.trim()) ||
  /\/dashboard(\/|$|\?)/i.test(startUrl);
if (!looksDashboard) {{
  return {{
    ok: true, skipped: true, clicked: false, navigated: false,
    via: 'not_dashboard', final_url: startUrl,
  }};
}}
const APPLY_URL = {apply_url_lit};
const offDashboard = (u) => {{
  const s = String(u || '');
  return s && !/\/dashboard(\/|$|\?)/i.test(s);
}};
let clicked = false;
let clickErr = '';
// Scope the click to the "Apply for Benefits" todo card so we don't accidentally click
// the "Link to an Existing Case" or "Anything else" rows that share similar markup.
const card = page.locator('div.ux-card.todo-card').filter({{
  has: page.getByRole('heading', {{ name: /^\s*Apply for Benefits\s*$/i }}),
}}).first();
if ((await card.count()) > 0) {{
  const link = card.getByRole('link', {{ name: /start a new application/i }}).first();
  if ((await link.count()) > 0) {{
    try {{
      await link.waitFor({{ state: 'visible', timeout: 8000 }});
      await link.scrollIntoViewIfNeeded().catch(() => {{}});
      await link.click({{ timeout: 12000 }});
      clicked = true;
    }} catch (e) {{
      clickErr = String(e);
    }}
  }} else {{
    clickErr = 'no_start_link';
  }}
}} else {{
  clickErr = 'no_apply_card';
}}
// Give React Router a moment to swap routes after the click before we judge.
if (clicked) {{
  try {{
    await page.waitForURL((u) => offDashboard(u.toString()), {{ timeout: 6000 }});
  }} catch (_) {{
    // fall through to goto fallback
  }}
}}
let finalUrl = page.url();
if (offDashboard(finalUrl)) {{
  return {{
    ok: true, skipped: false, clicked: true, navigated: true,
    via: 'click', final_url: finalUrl, click_err: clickErr || null,
  }};
}}
// Click did not navigate (or no link found) — drive directly to the apply URL so
// the demo lands on the application experience deterministically.
try {{
  await page.goto(APPLY_URL, {{ waitUntil: 'domcontentloaded', timeout: 20000 }});
}} catch (e) {{
  return {{
    ok: true, skipped: true, clicked: clicked, navigated: false,
    via: 'goto_failed', final_url: page.url(),
    err: String(e), click_err: clickErr || null,
  }};
}}
await page.waitForTimeout(1500);
finalUrl = page.url();
return {{
  ok: true, skipped: false, clicked: clicked, navigated: true,
  via: 'goto_fallback', final_url: finalUrl, click_err: clickErr || null,
}};
"""


def run_playwright_apply_for_benefits_from_dashboard(
    *,
    playwright_execute: Any,
    browser_id: str,
    apply_url: str = APPLY_FOR_BENEFITS_URL,
) -> dict[str, Any]:
    """Best-effort hand-off from dashboard into the Apply for Benefits flow.

    Returns a dict with ``ok``, ``skipped``, ``clicked``, ``navigated``, ``via``
    (``not_dashboard`` / ``click`` / ``goto_fallback`` / ``goto_failed``) and
    ``final_url``. ``skipped`` is true when the dashboard was not detected or when
    we could not navigate away from it.
    """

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
