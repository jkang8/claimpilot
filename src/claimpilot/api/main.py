"""REST API bridging PersonaFixture → AgentBrief → optional CUA run for the React UI."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from claimpilot.brief import build_agent_brief
from claimpilot.config import Settings
from claimpilot.cua_loop import run_browser_cua_loop
from claimpilot.personas import load_persona_fixture
from claimpilot.ui_payloads import agent_brief_ui, dry_run_placeholder, run_result_ui

REPO_ROOT = Path(__file__).resolve().parents[3]

app = FastAPI(title="ClaimPilot API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def resolve_fixture(stem: str) -> Path:
    if not stem or "/" in stem or "\\" in stem or stem.startswith("."):
        raise HTTPException(status_code=400, detail="invalid fixture name")

    cleaned = stem.removesuffix(".json")
    p = REPO_ROOT / "fixtures" / f"{cleaned}.json"
    if not p.is_file():
        raise HTTPException(status_code=404, detail=f"fixture not found: {stem}")
    return p


class BriefRequest(BaseModel):
    fixture: str = Field(..., description="Fixture stem, e.g. oakland_snap")
    portal_url: str | None = None


class RunRequest(BriefRequest):
    entry_url: str | None = Field(None, description="Override initial navigation URL only.")
    max_steps: int = Field(60, ge=1, le=200)
    dry_run: bool = Field(True, description="If true, build brief without starting Lightcone.")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/fixtures")
def list_fixtures() -> dict[str, list[str]]:
    d = REPO_ROOT / "fixtures"
    names = sorted(p.stem for p in d.glob("*.json") if p.is_file())
    return {"fixtures": names}


@app.post("/api/brief")
def post_brief(body: BriefRequest) -> dict[str, Any]:
    path = resolve_fixture(body.fixture)
    persona = load_persona_fixture(path)
    brief = build_agent_brief(persona, portal_entry_url=body.portal_url)
    brief_id = f"brf_{uuid.uuid4().hex[:12]}"
    goal = body.portal_url or (str(brief.goal_entry_url) if brief.goal_entry_url else "")
    if not goal.strip():
        goal = "about:blank"
    return {"brief": agent_brief_ui(brief=brief, persona=persona, brief_id=brief_id, goal_url=goal)}


@app.post("/api/run")
def post_run(body: RunRequest) -> dict[str, Any]:
    path = resolve_fixture(body.fixture)
    persona = load_persona_fixture(path)
    brief = build_agent_brief(persona, portal_entry_url=body.portal_url)
    brief_id = f"brf_{uuid.uuid4().hex[:12]}"
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    goal = body.portal_url or (str(brief.goal_entry_url) if brief.goal_entry_url else "")
    if not goal.strip():
        goal = "about:blank"

    payload_brief = agent_brief_ui(brief=brief, persona=persona, brief_id=brief_id, goal_url=goal)

    if body.dry_run:
        placeholder = dry_run_placeholder(brief_id=brief_id, run_id=run_id)
        return {"brief": payload_brief, "run": placeholder}

    settings = Settings()
    key = settings.tzafon_api_key.strip()
    if not key:
        raise HTTPException(
            status_code=503,
            detail="TZAFON_API_KEY is not configured (set in .env for real runs)",
        )

    from tzafon import Lightcone

    client = Lightcone(api_key=key)
    kk = (settings.kernel_api_key or "").strip() or None
    rr = run_browser_cua_loop(
        client,
        brief,
        entry_url_override=body.entry_url,
        max_steps=body.max_steps,
        kernel_api_key=kk,
    )

    return {
        "brief": payload_brief,
        "run": run_result_ui(rr=rr, brief_id=brief_id, run_id=run_id),
    }


def run() -> None:
    """Serve the API with optional dev auto-reload (watches ``src``)."""

    import os

    import uvicorn

    host = os.environ.get("CLAIMPILOT_API_HOST", "127.0.0.1").strip()
    port = int(os.environ.get("CLAIMPILOT_API_PORT", "8799"))
    _reload_raw = os.environ.get("CLAIMPILOT_API_RELOAD", "true").strip().lower()
    reload_flag = _reload_raw in {"1", "true", "yes", "on"}

    watch = REPO_ROOT / "src"

    if reload_flag:
        uvicorn.run(
            "claimpilot.api.main:app",
            host=host,
            port=port,
            reload=True,
            reload_dirs=[str(watch)],
        )
        return

    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run()
