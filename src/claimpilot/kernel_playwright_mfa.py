"""BenefitsCal email MFA (``#securityQ`` / ``#nextBtn``) via Kernel ``playwright.execute``."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

log = logging.getLogger(__name__)


def benefitscal_email_mfa_probe_typescript() -> str:
    """Return TS that sets ``globalThis.__claimpilotMfaProbe`` to a result dict."""

    return r"""
await page.waitForTimeout(120);
const input = page.locator('#securityQ');
let inputVisible = false;
try {
  inputVisible = (await input.count()) > 0 && (await input.first().isVisible());
} catch (_) {
  inputVisible = false;
}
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
const blob = `${title}\n${h1}`.toLowerCase();
const titleHit = /\bmfa\b/.test(title) || /\bpasscode\b/i.test(title);
const copyHit =
  /verify/.test(blob) &&
  (/email/.test(blob) || /six\s*-?\s*digit/.test(blob) || /verification\s*code/.test(blob));
const detected = Boolean(inputVisible && (titleHit || copyHit));
return { detected };
"""


def benefitscal_email_mfa_submit_typescript(code: str) -> str:
    """Fill email OTP field, enable submit, click ``#nextBtn``."""

    c_lit = json.dumps(code)
    return rf"""
const CODE = {c_lit};
const digits = String(CODE || '').replace(/\D/g, '');
if (digits.length < 6 || digits.length > 10) {{
  return {{ ok: false, step: 'bad_code', err: 'expected 6-10 digits' }};
}}
const input = page.locator('#securityQ').first();
await input.waitFor({{ state: 'visible', timeout: 20000 }});
await input.click({{ timeout: 8000 }});
await input.click({{ clickCount: 3, timeout: 4000 }}).catch(() => {{}});
await page.keyboard.press('Backspace');
await input.pressSequentially(digits, {{ delay: 28 }});
await input.dispatchEvent('input');
await input.dispatchEvent('change');
const btn = page.locator('#nextBtn');
await btn.waitFor({{ state: 'visible', timeout: 15000 }});
for (let i = 0; i < 50; i++) {{
  const d = await btn.getAttribute('disabled');
  if (!d) break;
  await page.waitForTimeout(200);
}}
const stillDisabled = await btn.getAttribute('disabled');
if (stillDisabled) {{
  return {{ ok: false, step: 'submit_still_disabled', err: 'SUBMIT stayed disabled after entering code' }};
}}
await btn.click({{ timeout: 12000 }});
// SPA can sit on the MFA route for several seconds after SUBMIT; wait until the OTP field
// is gone (or timeout) before the API runs Terms/Dashboard gates — avoids racing React-router.
const tWait = Date.now();
while (Date.now() - tWait < 14000) {{
  let otpVisible = false;
  try {{
    const q = page.locator('#securityQ').first();
    otpVisible = (await q.count()) > 0 && (await q.isVisible().catch(() => false));
  }} catch (_) {{
    otpVisible = false;
  }}
  if (!otpVisible) break;
  await page.waitForTimeout(400);
}}
await page.waitForTimeout(800);
return {{ ok: true, step: 'mfa_submitted' }};
"""


def run_playwright_mfa_probe(*, playwright_execute: Any, browser_id: str) -> bool:
    """Return True when BenefitsCal email verification / MFA screen is present."""

    code = benefitscal_email_mfa_probe_typescript()
    try:
        resp = playwright_execute(browser_id, code=code)
    except Exception as e:  # noqa: BLE001
        log.debug("mfa probe API error: %s", e)
        return False

    raw: Any = getattr(resp, "result", None)
    if raw is None and hasattr(resp, "model_dump"):
        try:
            dumped = resp.model_dump(mode="python")
            raw = dumped.get("result") if isinstance(dumped, dict) else None
        except Exception:  # noqa: BLE001
            raw = None

    if isinstance(raw, dict):
        return bool(raw.get("detected"))
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return isinstance(parsed, dict) and bool(parsed.get("detected"))
        except json.JSONDecodeError:
            return False
    return False


def run_playwright_mfa_submit(*, playwright_execute: Any, browser_id: str, code: str) -> dict[str, Any]:
    """Enter OTP and click BenefitsCal SUBMIT for email MFA."""

    cleaned = re.sub(r"\D+", "", (code or "").strip())
    if len(cleaned) < 6:
        return {"ok": False, "step": "validate", "err": "code must have at least 6 digits"}

    ts = benefitscal_email_mfa_submit_typescript(cleaned)
    try:
        resp = playwright_execute(browser_id, code=ts)
    except Exception as e:  # noqa: BLE001
        log.warning("mfa submit API error: %s", e, exc_info=True)
        return {"ok": False, "step": "api", "err": str(e)[:500]}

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
            return parsed if isinstance(parsed, dict) else {"ok": False, "step": "parse", "err": raw[:300]}
        except json.JSONDecodeError:
            return {"ok": False, "step": "parse", "err": raw[:300]}
    return {"ok": False, "step": "result_shape", "err": repr(raw)[:200]}
