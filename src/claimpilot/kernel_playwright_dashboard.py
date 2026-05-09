"""BenefitsCal post-login **Dashboard** gate — drive the user from the dashboard into the
**Apply for Benefits** flow via Kernel ``playwright.execute``.

When the dashboard is **not** shown (e.g. still on terms / MFA / inside the application
flow), the script returns ``{ ok: true, skipped: true }`` and does nothing.

**Important:** ClaimPilot invokes this from the CUA loop **after every model step**. Todo-card
headings can remain in the DOM but hidden while the apply intro (overview / Helpful Tips) is
shown; matching hidden nodes used to trigger ``page.goto(ABHLT)``, which the portal often
answers by sending the user **back to the dashboard**. We therefore require **visible**
todo surfaces and treat apply-intro anchors (``#helpful_header``, ``#beginBtn``) as already
in the apply flow.

When the dashboard is shown we want a *deterministic* hand-off into the application
experience. BenefitsCal varies the first todo card:

- **In-progress:** heading ``Finish Your Application`` and a **CONTINUE** button
  (``aria-label`` contains ``Continue Apply For Benefits Flow``).
- **New:** heading ``Apply for Benefits`` and link **Start a new application**
  (often ``href="/"`` — React Router).

We therefore try, in order:

1. **CONTINUE** on the finish-application card (resume an existing draft).
2. **Start a new application** on the apply card (fresh flow).
3. If still on the dashboard **and** a Finish / Apply todo card was found but routing did
   not stick, ``page.goto`` the canonical ``ApplyForBenefits`` URL once.

If ``skip_goto_fallback`` is true (portal previously bounced the deep link back to the
dashboard), step 3 is skipped so we do not fight BenefitsCal in a redirect loop.

Deep links such as ``/ApplyForBenefits/ABHLT`` often **redirect to ``/Dashboard``** (or the
logged-in **home** route ``/`` with the same todo cards) unless the session entered apply
via the todo-card flow; we detect that bounce and report ``goto_rejected_back_to_dashboard``.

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
    *,
    skip_goto_fallback: bool = False,
) -> str:
    """If the BenefitsCal dashboard is shown, enter the apply flow; else no-op.

    Tries **CONTINUE** on ``Finish Your Application``, then **Start a new application**
    on ``Apply for Benefits``. Optional ``page.goto(apply_url)`` only when todo cards
    were present but navigation did not leave the dashboard — unless ``skip_goto_fallback``.
    """

    apply_url_lit = json.dumps(apply_url)
    skip_goto_lit = "true" if skip_goto_fallback else "false"
    return rf"""
const DASHBOARD_TITLE = /dashboard\s*\|\s*benefitscal/i;
const DASHBOARD_URL = /\/dashboard(\/|$|\?)/i;
const APPLY_URL_RX = /\/ApplyForBenefits\//i;
const APPLY_URL = {apply_url_lit};
const SKIP_GOTO_FALLBACK = {skip_goto_lit};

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

// If we're already in the apply flow, no work to do (URL and/or intro DOM — SPA URL can
// lag while Helpful Tips is already visible).
{{
  const s0 = await snapshot();
  if (APPLY_URL_RX.test(s0.url)) {{
    return {{
      ok: true, skipped: true, clicked: false, navigated: true,
      via: 'already_in_apply', final_url: s0.url,
    }};
  }}
  const helpful0 = page.locator('#helpful_header').first();
  if ((await helpful0.count()) > 0 && (await helpful0.isVisible().catch(() => false))) {{
    let u = '';
    try {{ u = page.url(); }} catch (_) {{}}
    return {{
      ok: true, skipped: true, clicked: false, navigated: true,
      via: 'already_in_apply', final_url: u || s0.url,
    }};
  }}
  const begin0 = page.locator('#beginBtn').first();
  if ((await begin0.count()) > 0 && (await begin0.isVisible().catch(() => false))) {{
    let u = '';
    try {{ u = page.url(); }} catch (_) {{}}
    return {{
      ok: true, skipped: true, clicked: false, navigated: true,
      via: 'already_in_apply', final_url: u || s0.url,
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
    if ((await finishH.count()) > 0 && (await finishH.isVisible().catch(() => false))) return true;
    const applyH = page.getByRole('heading', {{ name: /^\s*apply for benefits\s*$/i }}).first();
    if ((await applyH.count()) > 0 && (await applyH.isVisible().catch(() => false))) return true;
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
{{
  const helpful1 = page.locator('#helpful_header').first();
  if ((await helpful1.count()) > 0 && (await helpful1.isVisible().catch(() => false))) {{
    let u = '';
    try {{ u = page.url(); }} catch (_) {{}}
    return {{
      ok: true, skipped: true, clicked: false, navigated: true,
      via: 'already_in_apply', final_url: u || snap.url,
    }};
  }}
  const begin1 = page.locator('#beginBtn').first();
  if ((await begin1.count()) > 0 && (await begin1.isVisible().catch(() => false))) {{
    let u = '';
    try {{ u = page.url(); }} catch (_) {{}}
    return {{
      ok: true, skipped: true, clicked: false, navigated: true,
      via: 'already_in_apply', final_url: u || snap.url,
    }};
  }}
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
// Logged-in shell is sometimes ``/Dashboard`` and sometimes SPA home ``/`` (same todo cards).
// ``offDashboard`` / ``dashboardUrlNow`` must agree with that, or we mis-detect navigation and
// skip the ``goto`` fallback while still on the welcome home page.
function pathnameNorm(u) {{
  try {{
    return new URL(u).pathname.replace(/\/+$/, '') || '/';
  }} catch (_) {{
    return '';
  }}
}}
function stillOnDashboardOrHomeUrl(u) {{
  const s = String(u || '');
  if (!s || APPLY_URL_RX.test(s)) return false;
  if (/\/dashboard(\/|$|\?)/i.test(s)) return true;
  return pathnameNorm(s) === '/';
}}
const offDashboard = (u) => {{
  const s = String(u || '');
  if (!s) return false;
  if (APPLY_URL_RX.test(s)) return true;
  if (/\/dashboard(\/|$|\?)/i.test(s)) return false;
  const p = pathnameNorm(s);
  if (p === '/') return false;
  return true;
}};
async function dashboardUrlNow() {{
  try {{
    const url = page.url();
    if (/\/dashboard(\/|$|\?)/i.test(url)) return true;
    if (APPLY_URL_RX.test(url)) return false;
    if (pathnameNorm(url) !== '/') return false;
    let h1 = '';
    const h = page.locator('h1').first();
    if ((await h.count()) > 0) {{
      h1 = (await h.innerText().catch(() => '')) || '';
    }}
    return /^\s*welcome,\s+\S/i.test(h1.trim());
  }} catch (_) {{
    return false;
  }}
}}
let clicked = false;
let clickErr = '';
// 1) In-progress application — "Finish Your Application" + CONTINUE (primary path when a
// draft exists; the first card is no longer "Apply for Benefits").
const finishCard = page.locator('div.ux-card.todo-card').filter({{
  has: page.getByRole('heading', {{ name: /finish\\s+your\\s+application/i }}),
}}).first();
const hasFinishCard =
  (await finishCard.count()) > 0 && (await finishCard.isVisible().catch(() => false));
const applyCard = page.locator('div.ux-card.todo-card').filter({{
  has: page.getByRole('heading', {{ name: /^\s*Apply for Benefits\s*$/i }}),
}}).first();
const hasApplyCard =
  (await applyCard.count()) > 0 && (await applyCard.isVisible().catch(() => false));

if (hasFinishCard) {{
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
if (hasApplyCard) {{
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
}} else if (!hasFinishCard) {{
  clickErr = clickErr || 'no_apply_card';
}}

const stillDash = await dashboardUrlNow();
const hadTodoCards = hasFinishCard || hasApplyCard;

// Do **not** bail here when todo cards are missing: post-MFA / slow SPA often paints Welcome
// before ``.todo-card`` headings pass visibility checks; we still have ``page.goto(ABHLT)``
// below. Previously ``no_apply_todo_cards`` skipped that goto entirely.

if (stillDash && SKIP_GOTO_FALLBACK) {{
  return {{
    ok: true, skipped: true, clicked: clicked, navigated: false,
    via: 'skip_goto_still_on_dashboard', final_url: page.url(),
    click_err: clickErr || null,
  }};
}}

if (!stillDash) {{
  let u = '';
  try {{ u = page.url(); }} catch (_) {{}}
  return {{
    ok: true, skipped: true, clicked: clicked, navigated: APPLY_URL_RX.test(u),
    via: APPLY_URL_RX.test(u) ? 'already_off_dashboard_apply' : 'left_dashboard_other',
    final_url: u, click_err: clickErr || null,
  }};
}}

// Still on dashboard/home shell — try deep link once (often rejected by BenefitsCal unless
// the SPA opened apply first; caller disables via SKIP_GOTO_FALLBACK after bounce).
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
await page.waitForTimeout(500);
const settleDeadline = Date.now() + 9000;
let landedUrl = page.url();
while (Date.now() < settleDeadline) {{
  landedUrl = page.url();
  if (APPLY_URL_RX.test(landedUrl)) {{
    return {{
      ok: true, skipped: false, clicked: clicked, navigated: true,
      via: 'goto_fallback', final_url: landedUrl, click_err: clickErr || null,
    }};
  }}
  if (!stillOnDashboardOrHomeUrl(landedUrl)) {{
    return {{
      ok: true, skipped: false, clicked: clicked, navigated: true,
      via: 'goto_fallback_other', final_url: landedUrl, click_err: clickErr || null,
    }};
  }}
  await page.waitForTimeout(450);
}}
landedUrl = page.url();
if (APPLY_URL_RX.test(landedUrl)) {{
  return {{
    ok: true, skipped: false, clicked: clicked, navigated: true,
    via: 'goto_fallback', final_url: landedUrl, click_err: clickErr || null,
  }};
}}
if (stillOnDashboardOrHomeUrl(landedUrl)) {{
  return {{
    ok: true, skipped: false, clicked: clicked, navigated: false,
    via: 'goto_rejected_back_to_dashboard', final_url: landedUrl,
    click_err: clickErr || null,
  }};
}}
return {{
  ok: true, skipped: false, clicked: clicked, navigated: true,
  via: 'goto_fallback_other', final_url: landedUrl, click_err: clickErr || null,
}};
"""


def run_playwright_apply_for_benefits_from_dashboard(
    *,
    playwright_execute: Any,
    browser_id: str,
    apply_url: str = APPLY_FOR_BENEFITS_URL,
    skip_goto_fallback: bool = False,
) -> dict[str, Any]:
    """Best-effort hand-off from dashboard into the Apply for Benefits flow.

    Returns a dict with ``ok``, ``skipped``, ``clicked``, ``navigated``, ``via``
    (``not_dashboard`` / ``continue_apply`` / ``click`` / ``goto_fallback`` /
    ``goto_rejected_back_to_dashboard`` / ``skip_goto_still_on_dashboard`` /
    ``goto_failed``) and ``final_url``. ``skipped`` is true
    when the dashboard was not detected or when we could not navigate away from it.
    """

    code = benefitscal_dashboard_apply_typescript(
        apply_url=apply_url,
        skip_goto_fallback=skip_goto_fallback,
    )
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
