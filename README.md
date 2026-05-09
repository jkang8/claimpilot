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

## Setup

Secrets belong in `.env`, which is gitignored—do not commit API keys.

```bash
# When .env.example exists:
# cp .env.example .env
```

(Add package manager and install steps here once `package.json` or `pyproject.toml` lands.)

## License

MIT — see [LICENSE](./LICENSE).

---

*Eligibility outputs in demos or stubs are illustrative only. Benefits rules vary by jurisdiction and circumstance; ClaimPilot does not replace official agencies or professional advice.*
