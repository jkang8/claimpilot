"""BenefitsCal **Apply for Benefits** interstitials — deterministic clicks via Kernel Playwright.

Clicks through informational gates so Northstar does not spend steps on **BEGIN** /
**Helpful Tips → Next**, and the early **preferred language** trio (English defaults + **Next**):

- **Application Process Overview** — primary **BEGIN** inside ``#beginBtn``.
- **Helpful Tips** — bottom bar **Next** (``common_continue`` primary).
- **What's your preferred language?** — ``#primarylang`` / ``#spokenlang`` / ``#applang`` set to
  English (option value ``03``), then footer **Next**.

**What's your name?** is left to the CUA agent: it should ask the operator for first/last and type
them (see ``AgentBrief`` copy in ``brief.py``).

Only runs when the URL matches ``/ApplyForBenefits/``. Gates are matched by copy/DOM so we do
not hammer **Next** on real question screens.
"""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger(__name__)


def benefitscal_apply_interstitial_typescript() -> str:
    """Return TS for Kernel ``playwright.execute`` — clear apply intro screens when present."""

    return r"""
const APPLY_RX = /\/ApplyForBenefits\//i;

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

let snap0 = await snapshot();
if (!APPLY_RX.test(snap0.url)) {
  return {
    ok: true, skipped: true, reason: 'not_apply_flow', actions: [], final_url: snap0.url,
  };
}

const actions = [];
for (let iter = 0; iter < 10; iter++) {
  await page.waitForTimeout(250);
  const snap = await snapshot();
  const url = snap.url;
  if (!APPLY_RX.test(url)) {
    break;
  }

  let helpfulText = '';
  try {
    const hh = page.locator('#helpful_header');
    if ((await hh.count()) > 0) {
      helpfulText = (await hh.innerText().catch(() => '')) || '';
    }
  } catch (_) {}

  const beginBtn = page
    .locator('#beginBtn button.ux-btn-primary')
    .filter({ hasText: /^BEGIN$/i })
    .first();
  const overviewSignals =
    /application\s+process\s+overview/i.test(snap.title) ||
    /ready\s+to\s+do\s+this/i.test(snap.h1);
  let hasBegin = (await beginBtn.count()) > 0;

  if (overviewSignals || hasBegin) {
    if (!hasBegin) {
      await page.waitForTimeout(600);
      continue;
    }
    try {
      await beginBtn.waitFor({ state: 'visible', timeout: 8000 });
      await beginBtn.scrollIntoViewIfNeeded().catch(() => {});
      await beginBtn.click({ timeout: 12000 });
      actions.push({ via: 'overview_begin' });
      await page.waitForTimeout(1400);
      continue;
    } catch (e) {
      actions.push({ via: 'overview_begin', err: String(e) });
      break;
    }
  }

  const looksHelpful =
    /tips\s+to\s+fill\s+out\s+an\s+application/i.test(snap.title) ||
    /\bhelpful\s+tips\b/i.test(helpfulText);

  if (looksHelpful) {
    const nextBtn = page
      .locator(
        '.ux-btn-group-nxt-summary button[type="button"][name="common_continue"][wcmkey="common_continue"][mode="primary"]',
      )
      .first();
    if ((await nextBtn.count()) === 0) {
      break;
    }
    try {
      await nextBtn.waitFor({ state: 'visible', timeout: 8000 });
      await nextBtn.scrollIntoViewIfNeeded().catch(() => {});
      await nextBtn.click({ timeout: 12000 });
      actions.push({ via: 'helpful_next' });
      await page.waitForTimeout(1400);
      continue;
    } catch (e) {
      actions.push({ via: 'helpful_next', err: String(e) });
      break;
    }
  }

  let langTriplet = false;
  try {
    const nPrimary = await page.locator('#primarylang').count();
    const nSpoken = await page.locator('#spokenlang').count();
    const nApp = await page.locator('#applang').count();
    langTriplet = nPrimary > 0 && nSpoken > 0 && nApp > 0;
  } catch (_) {}
  const langBlob = `${snap.title}\n${snap.h1}`;
  let hasMainHeader = false;
  try {
    hasMainHeader = (await page.locator('#mainheader').count()) > 0;
  } catch (_) {}
  const looksLangPrefs =
    langTriplet &&
    (hasMainHeader || /\bpreferred\s+language\b/i.test(langBlob));
  if (looksLangPrefs) {
    const LANG_EN = '03';
    try {
      const primary = page.locator('#primarylang').first();
      const spoken = page.locator('#spokenlang').first();
      const appLang = page.locator('#applang').first();
      await primary.waitFor({ state: 'visible', timeout: 8000 });
      await spoken.waitFor({ state: 'visible', timeout: 8000 });
      await appLang.waitFor({ state: 'visible', timeout: 8000 });
      await primary.selectOption(LANG_EN);
      await spoken.selectOption(LANG_EN);
      await appLang.selectOption(LANG_EN);
      actions.push({ via: 'lang_prefs_english' });
      await page.waitForTimeout(400);
    } catch (e) {
      actions.push({ via: 'lang_prefs_english', err: String(e) });
      break;
    }
    try {
      const langNext = page
        .locator(
          '.ux-btn-group-nxt-summary button[type="button"][name="common_continue"][wcmkey="common_continue"][mode="primary"]',
        )
        .first();
      await langNext.waitFor({ state: 'visible', timeout: 8000 });
      await langNext.scrollIntoViewIfNeeded().catch(() => {});
      await langNext.click({ timeout: 12000 });
      actions.push({ via: 'lang_prefs_next' });
      await page.waitForTimeout(1400);
      continue;
    } catch (e) {
      actions.push({ via: 'lang_prefs_next', err: String(e) });
      break;
    }
  }

  break;
}

const finalUrl = (() => {
  try {
    return page.url();
  } catch (_) {
    return '';
  }
})();
return {
  ok: true,
  skipped: actions.length === 0,
  actions,
  final_url: finalUrl,
};
"""


def run_playwright_apply_flow_interstitial(
    *,
    playwright_execute: Any,
    browser_id: str,
) -> dict[str, Any]:
    """Best-effort apply intro navigation; ``skipped`` when no matching gate was active."""

    code = benefitscal_apply_interstitial_typescript()
    try:
        resp = playwright_execute(browser_id, code=code)
    except Exception as e:  # noqa: BLE001
        log.warning("apply interstitial API error: %s", e, exc_info=True)
        return {"ok": False, "skipped": False, "actions": [], "err": str(e)[:500]}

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
