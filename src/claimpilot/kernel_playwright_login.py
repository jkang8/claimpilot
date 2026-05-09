"""Kernel ``playwright.execute`` helpers — deterministic login before CUA."""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger(__name__)


def benefitscal_login_seed_typescript(username: str, password: str) -> str:
    """Return TS for Kernel ``playwright.execute`` — BenefitsCal ``ux-login-card`` / Lift UX."""

    u_lit = json.dumps(username)
    p_lit = json.dumps(password)
    return f"""
const USER = {u_lit};
const PASS = {p_lit};
await page.waitForTimeout(800);

// BenefitsCal Lift: both ``userID`` (email) and ``password`` must be entered before ``#login``.
const card = page.locator('.ux-login-card');
const emailScoped = card.locator('input[model="userID"]');
const emailGlobal = page.locator('input[model="userID"]:visible');
const email = (await emailScoped.count()) > 0 ? emailScoped.first() : emailGlobal.first();

const passScoped = card.locator('input[model="password"]');
const passGlobal = page.locator('input[model="password"]:visible');
const pwd = (await passScoped.count()) > 0 ? passScoped.first() : passGlobal.first();

async function fillAndVerify(loc: any, value: string, step: string): Promise<any> {{
  try {{
    await loc.waitFor({{ state: 'visible', timeout: 15000 }});
  }} catch (e) {{
    return {{ ok: false, err: `${{step}}:visible:${{String(e)}}` }};
  }}
  try {{
    await loc.click({{ timeout: 5000 }});
    await loc.fill('');
    await loc.fill(value);
    try {{
      await loc.blur();
    }} catch {{
      await page.keyboard.press('Tab');
    }}
  }} catch (e) {{
    return {{ ok: false, err: `${{step}}:fill:${{String(e)}}` }};
  }}
  let got = (await loc.inputValue()).trim();
  if (got !== value) {{
    try {{
      await loc.click({{ timeout: 3000 }});
      await loc.fill('');
      await loc.pressSequentially(value, {{ delay: 12 }});
      got = (await loc.inputValue()).trim();
    }} catch (e2) {{
      return {{ ok: false, err: `${{step}}:sequential:${{String(e2)}}` }};
    }}
  }}
  if (got !== value) {{
    return {{ ok: false, err: `${{step}}:verify:len${{got.length}}` }};
  }}
  return {{ ok: true }};
}}

const rUser = await fillAndVerify(email, USER, 'email_userid');
if (!rUser.ok) {{
  return {{ ok: false, step: 'email_userid', err: rUser.err || 'email' }};
}}

const rPass = await fillAndVerify(pwd, PASS, 'password');
if (!rPass.ok) {{
  return {{ ok: false, step: 'password_fill', err: rPass.err || 'password' }};
}}

const loginBtn = page.locator('button#login').or(
  page.getByRole('button', {{ name: /log\\s*in/i }})
);
try {{
  await loginBtn.first().waitFor({{ state: 'visible', timeout: 8000 }});
  await loginBtn.first().click({{ timeout: 8000 }});
}} catch (e) {{
  return {{ ok: false, step: 'submit_click', err: String(e) }};
}}

return {{
  ok: true,
  step: 'filled_and_submitted',
  verified: {{ emailLen: USER.length, passwordLen: PASS.length }},
}};
"""


def run_playwright_login_seed(
    *,
    playwright_execute: Any,
    browser_id: str,
    username: str,
    password: str,
) -> dict[str, Any]:
    """Call Kernel ``playwright.execute``; return parsed result dict (``ok`` boolean)."""

    code = benefitscal_login_seed_typescript(username, password)
    try:
        resp = playwright_execute(browser_id, code=code)
    except Exception as e:  # noqa: BLE001
        log.warning("playwright seed login API error: %s", e, exc_info=True)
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
            if isinstance(parsed, dict):
                return parsed
            return {"ok": False, "step": "parse", "err": raw[:300]}
        except json.JSONDecodeError:
            return {"ok": False, "step": "parse", "err": raw[:300]}
    return {"ok": False, "step": "result_shape", "err": repr(raw)[:200]}
