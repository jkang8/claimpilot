# ClaimPilot

AI-assisted navigation of **government benefit portals** (no stable public APIs). A user describes their situation; the system maps it to likely programs, drives a **real browser** with a **computer-use** loop, and **stops before final submit** for human review.

## Product boundaries

- **Automation path (Kernel + CUA):** cloud browser session, screenshot → model action → execute, retries, max steps, observability (logs / live view / recording). Enforces **no final submit** in code, not only in prompts.
- **Structured layer:** household schema, eligibility **estimates** (never present as legal determination), **task brief** for the agent, post-run **plain-English summary** and next steps. Keep PII out of logs where possible; redact in demo outputs.

## Intended stack (reference)

- **Kernel** — sandboxed Chromium, session lifecycle, auth/stealth helpers, live view / recordings.
- **Lightcone / Northstar** — computer-use model and/or Responses API loop (screenshot in, actions out).
- **Claude (app layer)** — intake, mapping user story → structured data + brief, recap copy. Not the same as “authoritative eligibility.”

## Contracts

Define early and keep stable during a sprint:

1. **`AgentBrief`** — goal URL or entry path, hard constraints (e.g. stop at review screen), field mapping from structured intake, escalation rules when the portal asks for unknowns.
2. **`RunResult`** — `steps` or step count, `stoppedBecause`, `fieldsTouched` / `questionsForUser`, optional raw log path. Consumer: summary UI or CLI.

## Engineering defaults

- Prefer **one golden path** over full coverage; static HTML or recorded runs are acceptable when portals are hostile.
- Small, reviewable diffs; no drive-by refactors or unrelated files.
- Timeouts and **circuit breakers** on the agent loop; fail loud with a user-visible reason.

## Compliance / trust language

- Use **“likely eligible” / “for demo”** where rules are approximated. Do not claim legal or official determination. Surface **missing documents** and **human review** before any submit.

## Repo

**Python ([uv](https://docs.astral.sh/uv/)),** `src/claimpilot/`: **`PersonaFixture`**, **`AgentBrief`**, **`RunResult`** in `contracts.py`; `build_agent_brief()` + `render_cua_user_text()` in `brief.py`; `run_browser_cua_loop()` (**Lightcone [`tzafon`](https://docs.lightcone.ai/) `browser`** + Responses CUA); `Safety` fragments in `safety.py`. CLI entry: `uv run claimpilot …`. Env: **`config.Settings`**. Export schema: `uv run python -m claimpilot.export_schemas`.
