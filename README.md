# ClaimPilot

An AI-assisted agent that navigates **government benefit portals** in a **real browser** so people can complete complex applications without learning every system by hand. ClaimPilot gathers your situation in plain language, estimates which programs might apply (**not legal advice**), runs a computer-use loop against the live site, **stops before final submit**, and summarizes what changed and what to do next.

## Why this exists

Public benefits often have **no real API**. Portals assume you already speak bureaucratese and have hours to spare. Billions in aid go unused partly because **the UX is the barrier**, not eligibility alone. ClaimPilot treats the portal as what it is: a GUI meant for humans, approached the same way—just with repeatable tooling and oversight.

## How it fits together

| Layer | Role |
| --- | --- |
| **Structured intake** | Household and income facts → validated schema, eligibility **estimates**, and an **`AgentBrief`** with goals and constraints. |
| **Browser runtime** ([Kernel](https://www.kernel.sh/)) | Sandboxed Chromium, sessions, stealth/auth helpers where useful; live view or recordings for transparency. |
| **Computer-use** ([Lightcone / Northstar](https://docs.lightcone.ai/)) | Screenshot → model-proposed actions → execution in the loop until the brief is satisfied or a human must step in. |
| **Review** | Automation halts short of binding submit; plain-English recap for the applicant. |

Core handoff artifacts: **`AgentBrief`** (what to achieve, what never to click) and **`RunResult`** (what happened, what’s still unknown).

## Repo status

The codebase is early. Product intent and engineering defaults live in [CLAUDE.md](./CLAUDE.md). Cursor helpers live under [.cursor/rules](./.cursor/rules/).

## Cursor: Lightcone MCP

This repo includes [`.cursor/mcp.json`](.cursor/mcp.json), which starts the [**Lightcone MCP server**](https://docs.lightcone.ai/integrations/mcp/index.md) (`@tzafon/lightcone-mcp`) so Cursor Agent can drive a Lightcone browser session (`create_session`, `navigate`, `click`, `type`, `screenshot`, etc.).

1. Copy [`.env.example`](.env.example) to `.env` and set **`TZAFON_API_KEY`** (your key from [Lightcone authentication](https://docs.lightcone.ai/guides/authentication/index.md)).
2. **Restart Cursor** (or reload the window) after changing `.env` or `mcp.json`.
3. **Settings → Tools & MCP**: confirm **`lightcone`** is enabled.
4. In chat, use Agent with tools enabled; approve Lightcone tool calls unless you turned on auto-run.

If you prefer shell-wide keys instead of a project `.env`, set `TZAFON_API_KEY` in your environment and optionally add `"env": { "TZAFON_API_KEY": "${env:TZAFON_API_KEY}" }` to that server entry in **`~/.cursor/mcp.json`** per [Cursor MCP interpolation](https://cursor.com/docs/mcp.md#config-interpolation).

**Troubleshooting:** Output panel → **MCP Logs** (`Cmd+Shift+U` on Mac).

**Verify API key (no MCP):** from the repo root:

- `uv run python scripts/test_lightcone_auth.py` (**preferred** — uses [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) + `.env`)
- or `node scripts/test-lightcone-auth.mjs`

Expect **`Lightcone chat API OK`** when the key is valid.

## Setup

Secrets belong in `.env`, which is gitignored—do not commit API keys.

Requirements: **[uv](https://docs.astral.sh/uv/)** and **Python 3.11+**.

```bash
cp .env.example .env
# Edit .env: TZAFON_API_KEY=... (Kernel / Anthropic lines optional until integrated)

uv sync --extra dev
uv run pytest
uv run ruff check src tests

uv run python -m claimpilot.export_schemas  # stdout: JSON Schema for PersonaFixture, AgentBrief, RunResult
```

Layout: **`src/claimpilot/`** (contracts + config); **`fixtures/`** (persona JSON); **`tests/`** smoke tests.

## CLI (`uv run claimpilot …`)

Examples (from repo root):

```bash
uv run claimpilot brief -f fixtures/oakland_snap.json
uv run claimpilot render-cua -f fixtures/oakland_snap.json
uv run claimpilot run-cua -f fixtures/oakland_snap.json \
  --entry-url https://example.com --dry-run
```

`run-cua` without `--dry-run` starts a Lightcone **`browser`** session and runs Northstar via the Responses API (**costs API usage**). Use `--portal-url` or `--entry-url` to steer the opening navigation; **`blocked_url_fragments`** on **`AgentBrief`** plus built-in defaults block obvious submit-like URLs.

## License

MIT — see [LICENSE](./LICENSE).

---

*Eligibility outputs in demos or stubs are illustrative only. Benefits rules vary by jurisdiction and circumstance; ClaimPilot does not replace official agencies or professional advice.*
