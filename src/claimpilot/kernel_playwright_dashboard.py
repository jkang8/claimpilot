"""BenefitsCal post-login **Dashboard** gate — drive the user from the dashboard into the
**Apply for Benefits** flow via Kernel ``playwright.execute``.

When the dashboard is **not** shown (e.g. still on terms / MFA / inside the application
flow), the script returns ``{ ok: true, skipped: true }`` and does nothing.

When the dashboard is shown we want a *deterministic* hand-off into the application
experience. BenefitsCal varies the first todo card:

- **In-progress:** heading ``Finish Your Application`` and a **CONTINUE** button
  (``aria-label`` contains ``Continue Apply For Benefits Flow``).
- **New:** heading ``Apply for Benefits`` and link **Start a new application**
  (often ``href="/"`` — React Router).

We therefore try, in order:

1. **CONTINUE** on the finish-application card (resume an existing draft).
2. **Start a new application** on the apply card (fresh flow).
3. If still on the dashboard, ``page.goto`` the canonical ``ApplyForBenefits`` URL.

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
    """If the BenefitsCal dashboard is shown, enter the apply flow; else no-op.

    Tries **CONTINUE** on ``Finish Your Application``, then **Start a new application**
    on ``Apply for Benefits``, then ``page.goto(apply_url)``.
    """

    apply_url_lit = json.dumps(apply_url)
    return rf"""
const DASHBOARD_TITLE = /dashboard\s*\|\s*benefitscal/i;
const DASHBOARD_URL = /\/dashboard(\/|$|\?)/i;
const APPLY_URL_RX = /\/ApplyForBenefits\//i;
const APPLY_URL = {apply_url_lit};

async function snapshot() {{
  let title = '';
  try {{ title = await page.title(); }} catch (_) {{}}
  let h1 = '';
  try {{
    const h = page.locator('h1').first();
    if ((await h.count()) > 0) {{
      h1 = (await h.innerText().catch(() => '')) || '';
    }}
  }} catch (_) {{}}
  let url = '';
  try {{ url = page.url(); }} catch (_) {{}}
  return {{ title, h1, url }};
}}

// If we're already in the apply flow, no work to do.
{{
  const s0 = await snapshot();
  if (APPLY_URL_RX.test(s0.url)) {{
    return {{
      ok: true, skipped: true, clicked: false, navigated: true,
      via: 'already_in_apply', final_url: s0.url,
    }};
  }}
}}

// Poll for the dashboard to actually render its todo cards. After Terms accept the
// SPA can take several seconds before <h1>Welcome, …</h1> + the cards are present.
let snap = await snapshot();
const tWait = Date.now();
const haveDashboardCard = async () => {{
  try {{
    const finishH = page.getByRole('heading', {{ name: /finish\s+your\s+application/i }}).first();
    if ((await finishH.count()) > 0) return true;
    const applyH = page.getByRole('heading', {{ name: /^\s*apply for benefits\s*$/i }}).first();
    if ((await applyH.count()) > 0) return true;
  }} catch (_) {{}}
  return false;
}};
while (Date.now() - tWait < 12000) {{
  const looks =
    DASHBOARD_TITLE.test(snap.title) ||
    /^\s*welcome,\s+\S/i.test(snap.h1.trim()) ||
    DASHBOARD_URL.test(snap.url);
  if (looks && (await haveDashboardCard())) break;
  if (APPLY_URL_RX.test(snap.url)) break;
  await page.waitForTimeout(500);
  snap = await snapshot();
}}

if (APPLY_URL_RX.test(snap.url)) {{
  return {{
    ok: true, skipped: true, clicked: false, navigated: true,
    via: 'already_in_apply', final_url: snap.url,
  }};
}}

const looksDashboard =
  DASHBOARD_TITLE.test(snap.title) ||
  /^\s*welcome,\s+\S/i.test(snap.h1.trim()) ||
  DASHBOARD_URL.test(snap.url);
if (!looksDashboard) {{
  return {{
    ok: true, skipped: true, clicked: false, navigated: false,
    via: 'not_dashboard', final_url: snap.url,
  }};
}}
const offDashboard = (u) => {{
  const s = String(u || '');
  return s && !/\/dashboard(\/|$|\?)/i.test(s);
}};
let clicked = false;
let clickErr = '';
// 1) In-progress application — "Finish Your Application" + CONTINUE (primary path when a
// draft exists; the first card is no longer "Apply for Benefits").
const finishCard = page.locator('div.ux-card.todo-card').filter({{
  has: page.getByRole('heading', {{ name: /finish\\s+your\\s+application/i }}),
}}).first();
if ((await finishCard.count()) > 0) {{
  const contBtn = finishCard.getByRole('button', {{
    name: /continue apply for benefits flow|^\\s*continue\\s*$/i,
  }}).first();
  if ((await contBtn.count()) > 0) {{
    try {{
      await contBtn.waitFor({{ state: 'visible', timeout: 8000 }});
      await contBtn.scrollIntoViewIfNeeded().catch(() => {{}});
      await contBtn.click({{ timeout: 12000 }});
      clicked = true;
      try {{
        await page.waitForURL((u) => offDashboard(u.toString()), {{ timeout: 6000 }});
      }} catch (_) {{}}
      let u = page.url();
      if (offDashboard(u)) {{
        return {{
          ok: true, skipped: false, clicked: true, navigated: true,
          via: 'continue_apply', final_url: u, click_err: null,
        }};
      }}
    }} catch (e) {{
      clickErr = String(e);
    }}
  }}
}}
// 2) Fresh application — "Apply for Benefits" todo card + Start a new application.
clicked = false;
const applyCard = page.locator('div.ux-card.todo-card').filter({{
  has: page.getByRole('heading', {{ name: /^\s*Apply for Benefits\s*$/i }}),
}}).first();
if ((await applyCard.count()) > 0) {{
  const link = applyCard.getByRole('link', {{ name: /start a new application/i }}).first();
  if ((await link.count()) > 0) {{
    try {{
      await link.waitFor({{ state: 'visible', timeout: 8000 }});
      await link.scrollIntoViewIfNeeded().catch(() => {{}});
      await link.click({{ timeout: 12000 }});
      clicked = true;
      try {{
        await page.waitForURL((u) => offDashboard(u.toString()), {{ timeout: 6000 }});
      }} catch (_) {{}}
      let u2 = page.url();
      if (offDashboard(u2)) {{
        return {{
          ok: true, skipped: false, clicked: true, navigated: true,
          via: 'click', final_url: u2, click_err: clickErr || null,
        }};
      }}
    }} catch (e) {{
      clickErr = String(e);
    }}
  }} else {{
    clickErr = clickErr || 'no_start_link';
  }}
}} else {{
  clickErr = clickErr || 'no_apply_card';
}}
// Still on dashboard — drive directly to the apply URL so the demo lands on the
// application experience deterministically. Try a couple of waitUntil strategies
// because BenefitsCal occasionally hangs on full ``load``.
let gotoErr = '';
let gotoOk = false;
for (const wu of ['domcontentloaded', 'load']) {{
  try {{
    await page.goto(APPLY_URL, {{ waitUntil: wu, timeout: 20000 }});
    gotoOk = true;
    break;
  }} catch (e) {{
    gotoErr = String(e);
  }}
}}
if (!gotoOk) {{
  return {{
    ok: true, skipped: true, clicked: clicked, navigated: false,
    via: 'goto_failed', final_url: page.url(),
    err: gotoErr, click_err: clickErr || null,
  }};
}}
// Wait until the URL actually reflects the apply landing (BenefitsCal sometimes
// loads ``/Public/login`` first if it lost session); accept either Apply or login
// fallthrough as "navigated", let Northstar handle anything else.
const tGoto = Date.now();
let landedUrl = page.url();
while (Date.now() - tGoto < 8000) {{
  landedUrl = page.url();
  if (APPLY_URL_RX.test(landedUrl) || !DASHBOARD_URL.test(landedUrl)) break;
  await page.waitForTimeout(400);
}}
return {{
  ok: true, skipped: false, clicked: clicked, navigated: true,
  via: 'goto_fallback', final_url: landedUrl, click_err: clickErr || null,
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
    (``not_dashboard`` / ``continue_apply`` / ``click`` / ``goto_fallback`` /
    ``goto_failed``) and ``final_url``. ``skipped`` is true when the dashboard was
    not detected or when we could not navigate away from it.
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
