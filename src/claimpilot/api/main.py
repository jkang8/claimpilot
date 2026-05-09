"""REST API bridging PersonaFixture → AgentBrief → optional CUA run for the React UI."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import queue
import threading
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field

from claimpilot.brief import build_agent_brief
from claimpilot.config import Settings, cua_portal_credentials_kwargs, kernel_browser_run_kwargs
from claimpilot.contracts import AgentBrief
from claimpilot.cua_loop import run_browser_cua_loop
from claimpilot.personas import load_persona_fixture
from claimpilot.simulate_cua import simulated_demo_run
from claimpilot.kernel_mfa_hold import peek_held
from claimpilot.kernel_playwright_apply_interstitial import (
    run_playwright_apply_flow_interstitial,
)
from claimpilot.kernel_playwright_dashboard import (
    APPLY_FOR_BENEFITS_URL,
    run_playwright_apply_for_benefits_from_dashboard,
)
from claimpilot.kernel_playwright_mfa import run_playwright_mfa_submit
from claimpilot.kernel_playwright_terms import run_playwright_accept_benefitscal_terms
from claimpilot.ui_payloads import (
    agent_brief_ui,
    dry_run_placeholder,
    kernel_session_payload,
    run_result_ui,
    run_stream_placeholder_ui,
)

REPO_ROOT = Path(__file__).resolve().parents[3]

_portal_debug_log = logging.getLogger("claimpilot.portal_debug")


def _portal_debug_blob(event: str, **fields: Any) -> dict[str, Any]:
    """Single structured object for terminal + optional MFA response ``_debug`` copy-paste."""

    payload = {"event": event, **fields}
    _portal_debug_log.info("PORTAL_DEBUG %s", json.dumps(payload, default=str))
    return payload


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


def _env_flag(name: str) -> bool:
    v = (os.environ.get(name) or "").strip().lower()
    return v in {"1", "true", "yes", "on"}


def _simulate_browser_requested() -> bool:
    """When true with no TZAFON key, `/api/run` returns a deterministic demo RunResult."""

    return _env_flag("CLAIMPILOT_SIMULATE_BROWSER")


def _public_api_base() -> str:
    """Base URL ClaimPilot publishes for iframe demo pages (match Vite → API routing)."""

    raw = os.environ.get("CLAIMPILOT_PUBLIC_API_BASE", "").strip()
    if raw:
        return raw.rstrip("/")
    host = os.environ.get("CLAIMPILOT_API_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = int(os.environ.get("CLAIMPILOT_API_PORT", "8799"))
    return f"http://{host}:{port}"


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
    max_steps: int = Field(10, ge=1, le=200)
    dry_run: bool = Field(True, description="If true, build brief without starting Lightcone.")
    user_answers: dict[str, str] | None = Field(
        None, description="User replies from a prior paused run, folded into the next brief."
    )
    resume_kernel_session_id: str | None = Field(
        None,
        description=(
            "Kernel browser session id while the session is held after MFA — resumes Northstar "
            "without calling browsers.create (same live view)."
        ),
    )


class SessionMfaRequest(BaseModel):
    """Submit a BenefitsCal email OTP for a Kernel session paused on ``mfa_email_code_required``."""

    session_id: str = Field(..., min_length=4, description="Kernel browser id from the run envelope.")
    code: str = Field(..., min_length=4, description="Digits from the verification email (spaces ok).")


@app.get("/api/health")
def health() -> dict[str, Any]:
    settings = Settings()
    tz = bool((settings.tzafon_api_key or "").strip())
    kprof = bool((settings.kernel_browser_profile or "").strip())
    return {
        "status": "ok",
        "simulate_browser": _simulate_browser_requested(),
        "tzafon_configured": tz,
        "kernel_profile_configured": kprof,
        "kernel_browser_timeout_seconds": settings.kernel_browser_timeout_seconds,
    }


@app.get("/api/demo/embed", response_class=HTMLResponse)
def demo_embed_placeholder() -> HTMLResponse:
    """Static page so the dashboard iframe has a legal http(s) src in simulate mode."""

    html = """<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>ClaimPilot · simulated browser</title>
<style>
body { margin: 0; min-height: 100vh; display: grid; place-items: center;
  font: 14px ui-sans-serif, system-ui, sans-serif;
  background: linear-gradient(160deg,#0f172a,#1e293b);
  color: #e2e8f0;}
.card {
  padding: 1.5rem 2rem;
  border-radius: 12px;
  background: rgba(15,23,42,.55);
  border: 1px solid rgba(148,163,184,.25);
  max-width: 28rem;
  line-height: 1.5;
  text-align: center;
}
code { font-size:11px;background:rgba(0,0,0,.25);padding:2px 6px;border-radius:4px;}
</style>
<div class="card"><strong>ClaimPilot simulated live view</strong>
<p>This is a local placeholder HTML page (<code>/api/demo/embed</code>),
not Kernel or Lightcone chrome. Set <code>TZAFON_API_KEY</code> and unset
<code>CLAIMPILOT_SIMULATE_BROWSER</code> for real automation.</p></div>
</html>
"""
    return HTMLResponse(html)


@app.get("/api/fixtures")
def list_fixtures() -> dict[str, list[str]]:
    d = REPO_ROOT / "fixtures"
    names = sorted(p.stem for p in d.glob("*.json") if p.is_file())
    return {"fixtures": names}


def _bundle_for_run(body: RunRequest) -> tuple[AgentBrief, str, str, dict[str, Any]]:
    """Shared brief / ids / UI brief payload."""

    path = resolve_fixture(body.fixture)
    persona = load_persona_fixture(path)
    brief = build_agent_brief(
        persona,
        portal_entry_url=body.portal_url,
        user_answers=body.user_answers or {},
    )
    brief_id = f"brf_{uuid.uuid4().hex[:12]}"
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    goal = body.portal_url or (str(brief.goal_entry_url) if brief.goal_entry_url else "")
    if not goal.strip():
        goal = "about:blank"
    payload_brief = agent_brief_ui(brief=brief, persona=persona, brief_id=brief_id, goal_url=goal)
    return brief, brief_id, run_id, payload_brief


def _nd_stream(obj: Any) -> bytes:
    """One NDJSON row for ``application/x-ndjson`` responses."""

    return (json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


@app.post("/api/brief")
def post_brief(body: BriefRequest) -> dict[str, Any]:
    path = resolve_fixture(body.fixture)
    persona = load_persona_fixture(path)
    brief = build_agent_brief(
        persona,
        portal_entry_url=body.portal_url,
        user_answers={},
    )
    brief_id = f"brf_{uuid.uuid4().hex[:12]}"
    goal = body.portal_url or (str(brief.goal_entry_url) if brief.goal_entry_url else "")
    if not goal.strip():
        goal = "about:blank"
    return {"brief": agent_brief_ui(brief=brief, persona=persona, brief_id=brief_id, goal_url=goal)}


@app.post("/api/run")
def post_run(body: RunRequest) -> dict[str, Any]:
    brief, brief_id, run_id, payload_brief = _bundle_for_run(body)

    if body.dry_run:
        placeholder = dry_run_placeholder(brief_id=brief_id, run_id=run_id)
        return {"brief": payload_brief, "run": placeholder}

    settings = Settings()
    key = (settings.tzafon_api_key or "").strip()

    sim = _simulate_browser_requested()
    if sim and not key:
        embed_url = _public_api_base() + "/api/demo/embed"
        rr = simulated_demo_run(embed_page_url=embed_url)
        payload_run = run_result_ui(
            rr=rr,
            brief_id=brief_id,
            run_id=run_id,
            session_timeout_seconds=settings.kernel_browser_timeout_seconds,
        )
        return {"brief": payload_brief, "run": payload_run}

    if not key:
        raise HTTPException(
            status_code=503,
            detail=(
                "TZAFON_API_KEY is not configured. For a local demo without keys set "
                "CLAIMPILOT_SIMULATE_BROWSER=true (see .env.example)."
            ),
        )

    from tzafon import Lightcone

    client = Lightcone(api_key=key)
    rr = run_browser_cua_loop(
        client,
        brief,
        entry_url_override=body.entry_url,
        max_steps=body.max_steps,
        resume_kernel_session_id=(body.resume_kernel_session_id or "").strip() or None,
        **kernel_browser_run_kwargs(settings),
        **cua_portal_credentials_kwargs(settings),
    )

    return {
        "brief": payload_brief,
        "run": run_result_ui(
            rr=rr,
            brief_id=brief_id,
            run_id=run_id,
            session_timeout_seconds=settings.kernel_browser_timeout_seconds,
        ),
    }


@app.post("/api/session/mfa")
def post_session_mfa(body: SessionMfaRequest) -> dict[str, Any]:
    """Fill BenefitsCal ``#securityQ`` and click ``#nextBtn`` for a held Kernel browser (local demo)."""

    settings = Settings()
    sid = body.session_id.strip()
    if not sid:
        raise HTTPException(status_code=400, detail="session_id required")

    held = peek_held(sid)
    if held is None:
        raise HTTPException(
            status_code=404,
            detail="No MFA-pending browser for that session_id (wrong id, already submitted, or timed out).",
        )

    out = run_playwright_mfa_submit(
        playwright_execute=held.kernel.browsers.playwright.execute,
        browser_id=held.browser_id,
        code=body.code,
    )
    if not out.get("ok"):
        raise HTTPException(
            status_code=400,
            detail=str(out.get("err") or out.get("step") or "mfa_submit_failed"),
        )

    # BenefitsCal post-MFA chain is: Use Terms → Dashboard → (link) Apply for Benefits.
    # The CUA loop already returned with ``mfa_email_code_required`` (browser held alive),
    # so the in-loop gates can't fire. Drive the deterministic gates here so we land on
    # ``/ApplyForBenefits/ABHLT`` regardless of whether the React-router click sticks.
    terms_out = run_playwright_accept_benefitscal_terms(
        playwright_execute=held.kernel.browsers.playwright.execute,
        browser_id=held.browser_id,
    )
    dashboard_out = run_playwright_apply_for_benefits_from_dashboard(
        playwright_execute=held.kernel.browsers.playwright.execute,
        browser_id=held.browser_id,
    )
    interstitial_out = run_playwright_apply_flow_interstitial(
        playwright_execute=held.kernel.browsers.playwright.execute,
        browser_id=held.browser_id,
    )

    # Keep the held entry + Kernel browser alive after MFA so a follow-up resume
    # endpoint can pick the session back up on the apply page (Northstar continues
    # from there). The Kernel browser will eventually expire via ``timeout_seconds``.
    apply_landed = bool(dashboard_out.get("navigated"))
    final_url = str(dashboard_out.get("final_url") or "")
    dash_via = str(dashboard_out.get("via") or "")
    interstitial_actions = interstitial_out.get("actions") or []
    interstitial_touched = bool(interstitial_actions)
    resume_hint = (
        " Click **Run browser** to resume Northstar on this same live session "
        "(the MFA request already advanced the portal via Playwright)."
    )
    if apply_landed:
        detail = (
            f"Verification code submitted; portal driven toward apply flow ({final_url or 'see live view'})."
            + resume_hint
        )
    elif interstitial_touched:
        detail = (
            "Verification code submitted; apply intro screens were advanced in the live view."
            + resume_hint
        )
    else:
        detail = (
            "Verification code submitted. Check the live view for Terms or your BenefitsCal home."
            + (f" (dashboard gate: {dash_via})" if dash_via else "")
            + resume_hint
        )
    result: dict[str, Any] = {
        "ok": True,
        "step": out.get("step"),
        "browser_alive": True,
        "session_id": sid,
        "apply_url": APPLY_FOR_BENEFITS_URL,
        "terms": {
            "accepted": bool(terms_out.get("accepted")),
            "skipped": bool(terms_out.get("skipped")),
            "reason": terms_out.get("reason"),
        },
        "dashboard": {
            "clicked": bool(dashboard_out.get("clicked")),
            "navigated": apply_landed,
            "via": dashboard_out.get("via"),
            "final_url": final_url,
        },
        "apply_interstitial": {
            "skipped": bool(interstitial_out.get("skipped")),
            "actions": interstitial_actions,
            "final_url": str(interstitial_out.get("final_url") or ""),
        },
        "detail": detail,
    }
    if settings.debug_portal:
        dbg = _portal_debug_blob(
            "mfa_handoff_complete",
            session_id=sid,
            kernel_browser_id=held.browser_id,
            mfa_submit_step=out.get("step"),
            terms=dict(terms_out),
            dashboard=dict(dashboard_out),
            apply_interstitial=dict(interstitial_out),
        )
        result["_debug"] = dbg
    return result


@app.post("/api/run/stream")
async def post_run_stream(body: RunRequest) -> StreamingResponse:
    """NDJSON: ``start``, ``session`` (stream URL), ``trace``, ``final`` or ``error``."""

    brief, brief_id, run_id, payload_brief = _bundle_for_run(body)

    async def chunks() -> Any:
        if body.dry_run:
            placeholder = dry_run_placeholder(brief_id=brief_id, run_id=run_id)
            yield _nd_stream({"phase": "final", "brief": payload_brief, "run": placeholder})
            return

        settings = Settings()
        key = (settings.tzafon_api_key or "").strip()
        sim = _simulate_browser_requested()

        if sim and not key:
            embed_url = _public_api_base() + "/api/demo/embed"
            rr = simulated_demo_run(embed_page_url=embed_url)
            starter = run_stream_placeholder_ui(brief_id=brief_id, run_id=run_id)
            yield _nd_stream({"phase": "start", "brief": payload_brief, "run": starter})
            yield _nd_stream(
                {
                    "phase": "session",
                    "session": kernel_session_payload(
                        session_id=rr.session_id or "sim",
                        endpoints=dict(rr.session_endpoints or {}),
                        timeout_seconds=settings.kernel_browser_timeout_seconds,
                    ),
                },
            )
            for row in rr.trace_events:
                await asyncio.sleep(0.05)
                yield _nd_stream({"phase": "trace", "event": row})
            payload_run = run_result_ui(
                rr=rr,
                brief_id=brief_id,
                run_id=run_id,
                session_timeout_seconds=settings.kernel_browser_timeout_seconds,
            )
            yield _nd_stream({"phase": "final", "brief": payload_brief, "run": payload_run})
            return

        if not key:
            yield _nd_stream(
                {
                    "phase": "error",
                    "detail": (
                        "TZAFON_API_KEY is not configured. Use CLAIMPILOT_SIMULATE_BROWSER=true "
                        "for offline demos, or POST /api/run for a JSON error payload."
                    ),
                },
            )
            return

        starter = run_stream_placeholder_ui(brief_id=brief_id, run_id=run_id)
        yield _nd_stream({"phase": "start", "brief": payload_brief, "run": starter})

        q: queue.Queue[tuple[str, Any]] = queue.Queue()

        def worker() -> None:
            def sink(row: dict[str, Any]) -> None:
                q.put(("trace", row))

            def session_ready(sid: str | None, eps: dict[str, str]) -> None:
                q.put(
                    (
                        "session",
                        kernel_session_payload(
                            session_id=(sid if sid else "session"),
                            endpoints=dict(eps or {}),
                            timeout_seconds=settings.kernel_browser_timeout_seconds,
                        ),
                    ),
                )

            try:
                from tzafon import Lightcone

                resume_raw = (body.resume_kernel_session_id or "").strip() or None
                if settings.debug_portal:
                    _portal_debug_blob(
                        "run_stream_worker_start",
                        resume_kernel_session_id=resume_raw,
                        entry_url=(body.entry_url or "")[:240] or None,
                        max_steps=body.max_steps,
                        fixture_id=body.fixture,
                    )
                rr_inner = run_browser_cua_loop(
                    Lightcone(api_key=key),
                    brief,
                    entry_url_override=body.entry_url,
                    max_steps=body.max_steps,
                    resume_kernel_session_id=resume_raw,
                    trace_sink=sink,
                    session_sink=session_ready,
                    **kernel_browser_run_kwargs(settings),
                    **cua_portal_credentials_kwargs(settings),
                )
                if settings.debug_portal:
                    _portal_debug_blob(
                        "run_stream_worker_done",
                        stopped_because=rr_inner.stopped_because,
                        session_id=rr_inner.session_id,
                        step_count=rr_inner.step_count,
                    )
                q.put(("done", rr_inner))
            except Exception as exc:  # noqa: BLE001
                q.put(("fail", repr(exc)))

        threading.Thread(target=worker, daemon=True).start()

        while True:
            kind, payload = await asyncio.to_thread(q.get)
            if kind == "trace":
                yield _nd_stream({"phase": "trace", "event": payload})
            elif kind == "session":
                yield _nd_stream({"phase": "session", "session": payload})
            elif kind == "done":
                rr_done = payload
                payload_run = run_result_ui(
                    rr=rr_done,
                    brief_id=brief_id,
                    run_id=run_id,
                    session_timeout_seconds=settings.kernel_browser_timeout_seconds,
                )
                yield _nd_stream({"phase": "final", "brief": payload_brief, "run": payload_run})
                return
            elif kind == "fail":
                yield _nd_stream({"phase": "error", "detail": str(payload)})
                return

    return StreamingResponse(chunks(), media_type="application/x-ndjson")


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
