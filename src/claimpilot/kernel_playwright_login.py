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
    # Keep JS in a raw template so braces are not doubled for ``str.format``.
    return r"""
const USER = __USER_LITERAL__;
const PASS = __PASS_LITERAL__;
await page.waitForTimeout(600);

const card = page.locator('.ux-login-card');
const pick = async (scoped, global_) =>
  (await scoped.count()) > 0 ? scoped.first() : global_.first();

async function collectValidationMessages(page) {
  const texts = [];
  const seen = new Set();
  const push = (t) => {
    const s = String(t || '')
      .replace(/\s+/g, ' ')
      .trim();
    if (s.length > 2 && s.length < 600 && !seen.has(s)) {
      seen.add(s);
      texts.push(s);
    }
  };
  const selectors = [
    '.ux-login-card [role="alert"]',
    '.ux-login-card .ux-error-msg',
    '.ux-login-card .MuiFormHelperText-root',
    '.ux-login-card .Mui-error',
    '.ux-login-card [class*="error"]',
    '.ux-login-card .text-danger',
    '.ux-login-card .invalid-feedback',
    '.ux-login-card [aria-live="polite"]',
  ];
  for (const sel of selectors) {
    const loc = page.locator(sel);
    const n = await loc.count();
    for (let i = 0; i < Math.min(n, 8); i++) {
      try {
        const row = loc.nth(i);
        if (!(await row.isVisible())) continue;
        push(await row.innerText());
      } catch (_) {}
    }
  }
  const alerts = page.locator('[role="alert"]');
  const an = await alerts.count();
  for (let i = 0; i < Math.min(an, 6); i++) {
    try {
      const row = alerts.nth(i);
      if (!(await row.isVisible())) continue;
      push(await row.innerText());
    } catch (_) {}
  }
  return texts;
}

function validationGuidesRetry(blob) {
  const lower = blob.toLowerCase();
  const mentionsUser = /\b(user\s*name|username|e-?mail|email|user\s*id|userid|sign\s*-?\s*in\s*id)\b/i.test(
    blob,
  );
  const mentionsPass = /\bpassword\b/i.test(blob);
  const fieldProblem =
    /\b(required|missing|invalid|must\s+enter|cannot\s+be\s+empty|please\s+make\s+sure|please\s+enter|enter\s+your|to\s+enter)\b/i.test(
      blob,
    ) || /\bvalid\s+email\b/.test(lower);
  return {
    needUser: mentionsUser && fieldProblem,
    needPass: mentionsPass && fieldProblem,
  };
}

async function typeIntoField(input, text, delay) {
  const pg = input.page();
  await input.hover({ timeout: 5000 }).catch(() => {});
  await input.click({ timeout: 5000 });
  await input.click({ clickCount: 3, timeout: 4000 }).catch(() => {});
  await pg.keyboard.press('Backspace');
  await input.pressSequentially(text, { delay });
}

async function clickSubmit(submit) {
  const btn = submit.first();
  await btn.scrollIntoViewIfNeeded().catch(() => {});
  await btn.hover({ timeout: 4000 }).catch(() => {});
  await btn.click({ timeout: 8000 });
}

const usernameInput = await pick(
  card.locator('input[model="userID"]'),
  page.locator('input[model="userID"]:visible'),
);
const passwordInput = await pick(
  card.locator('input[model="password"]'),
  page.locator('input[model="password"]:visible'),
);
const submitInCard = card.locator('button#login');
const submit =
  (await submitInCard.count()) > 0 ? submitInCard : page.locator('button#login');

try {
  await usernameInput.waitFor({ state: 'visible', timeout: 15000 });
  await passwordInput.waitFor({ state: 'visible', timeout: 12000 });
} catch (e) {
  return { ok: false, step: 'locate_fields', err: String(e) };
}

const userDelay = 22;
const passDelay = 22;

async function readUserGot() {
  return (await usernameInput.inputValue()).trim();
}
async function readPassGot() {
  return (await passwordInput.inputValue()).trim();
}

try {
  await typeIntoField(usernameInput, USER, userDelay);
} catch (e) {
  return { ok: false, step: 'username_field', err: String(e) };
}
let uGot = await readUserGot();
if (uGot !== USER) {
  return { ok: false, step: 'username_field', err: `value_mismatch_len_${uGot.length}` };
}

try {
  await typeIntoField(passwordInput, PASS, passDelay);
} catch (e) {
  return { ok: false, step: 'password_field', err: String(e) };
}
let pGot = await readPassGot();
if (pGot !== PASS) {
  return { ok: false, step: 'password_field', err: `value_mismatch_len_${pGot.length}` };
}

await page.waitForTimeout(120);

try {
  await submit.first().waitFor({ state: 'visible', timeout: 8000 });
  await clickSubmit(submit);
} catch (e) {
  return { ok: false, step: 'submit_click', err: String(e) };
}

await page.waitForTimeout(750);
let validationMessages = await collectValidationMessages(page);
let stillLogin = await usernameInput.isVisible().catch(() => false);

if (!stillLogin) {
  return {
    ok: true,
    step: 'username_password_submit',
    validation_messages: validationMessages,
  };
}

if (validationMessages.length === 0) {
  await page.waitForTimeout(900);
  validationMessages = await collectValidationMessages(page);
  stillLogin = await usernameInput.isVisible().catch(() => false);
}

if (!stillLogin) {
  return {
    ok: true,
    step: 'username_password_submit',
    validation_messages: validationMessages,
  };
}

const blob0 = validationMessages.join(' ').toLowerCase();
let { needUser, needPass } = validationGuidesRetry(blob0);
if (validationMessages.length > 0 && (!needUser && !needPass)) {
  needUser = true;
  needPass = true;
}

if (validationMessages.length > 0 && stillLogin) {
  try {
    if (needUser) await typeIntoField(usernameInput, USER, 18);
    if (needPass) await typeIntoField(passwordInput, PASS, 18);
    await page.waitForTimeout(80);
    await clickSubmit(submit);
  } catch (e) {
    return {
      ok: false,
      step: 'validation_retry',
      err: String(e),
      validation_messages: validationMessages,
    };
  }
  await page.waitForTimeout(900);
  validationMessages = await collectValidationMessages(page);
  stillLogin = await usernameInput.isVisible().catch(() => false);
}

if (!stillLogin) {
  return {
    ok: true,
    step: 'username_password_submit',
    validation_messages: validationMessages,
    validation_retry: true,
  };
}

if (validationMessages.length > 0) {
  return {
    ok: false,
    step: 'portal_validation',
    err: 'portal_still_shows_validation',
    validation_messages: validationMessages,
    hint:
      'Use validation_messages as the guide for what to enter next (which field is missing or invalid); ' +
      're-focus that control and type the operator credentials with computer_use.',
  };
}

return {
  ok: true,
  step: 'username_password_submit',
  validation_messages: [],
};
""".replace("__USER_LITERAL__", u_lit).replace("__PASS_LITERAL__", p_lit)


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
        return {"ok": False, "step": "api", "err": str(e)[:500], "validation_messages": []}

    raw: Any = getattr(resp, "result", None)
    if raw is None and hasattr(resp, "model_dump"):
        try:
            dumped = resp.model_dump(mode="python")
            raw = dumped.get("result") if isinstance(dumped, dict) else None
        except Exception:  # noqa: BLE001
            raw = None

    def normalize(d: dict[str, Any]) -> dict[str, Any]:
        msgs = d.get("validation_messages")
        if isinstance(msgs, list):
            cleaned = [str(x).strip() for x in msgs if str(x).strip()]
            d = {**d, "validation_messages": cleaned}
        else:
            d = {**d, "validation_messages": []}
        return d

    if isinstance(raw, dict):
        return normalize(raw)
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return normalize(parsed)
            return {"ok": False, "step": "parse", "err": raw[:300], "validation_messages": []}
        except json.JSONDecodeError:
            return {"ok": False, "step": "parse", "err": raw[:300], "validation_messages": []}
    return {"ok": False, "step": "result_shape", "err": repr(raw)[:200], "validation_messages": []}
