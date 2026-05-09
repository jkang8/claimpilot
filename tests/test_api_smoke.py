import json

from fastapi.testclient import TestClient

from claimpilot.api.main import app


def test_health_ok() -> None:
    client = TestClient(app)
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert isinstance(body.get("tzafon_configured"), bool)
    assert isinstance(body.get("kernel_profile_configured"), bool)
    assert isinstance(body.get("kernel_browser_timeout_seconds"), int)


def test_list_fixtures() -> None:
    client = TestClient(app)
    r = client.get("/api/fixtures")
    assert r.status_code == 200
    fixtures = r.json().get("fixtures", [])
    assert "oakland_snap" in fixtures


def test_post_brief_shape() -> None:
    client = TestClient(app)
    r = client.post("/api/brief", json={"fixture": "oakland_snap"})
    assert r.status_code == 200
    payload = r.json()
    brief = payload["brief"]
    for key in ("brief_id", "goal_url", "program", "hard_constraints", "field_mapping"):
        assert key in brief


def test_demo_embed_ok() -> None:
    client = TestClient(app)
    r = client.get("/api/demo/embed")
    assert r.status_code == 200
    assert "ClaimPilot simulated" in r.text


def test_post_run_simulated_live(monkeypatch) -> None:
    monkeypatch.setenv("TZAFON_API_KEY", "")
    monkeypatch.delenv("CLAIMPILOT_PUBLIC_API_BASE", raising=False)
    monkeypatch.setenv("CLAIMPILOT_SIMULATE_BROWSER", "true")
    client = TestClient(app)
    r = client.post(
        "/api/run",
        json={"fixture": "oakland_snap", "dry_run": False, "max_steps": 60},
    )
    assert r.status_code == 200
    run = r.json()["run"]
    assert run["step_count"] == 3
    assert run["stopped_because"] == "simulated_browser"
    assert "/api/demo/embed" in (run["session"].get("live_view_url") or "")


def test_simulate_ndjson_stream_phases(monkeypatch) -> None:
    monkeypatch.setenv("TZAFON_API_KEY", "")
    monkeypatch.setenv("CLAIMPILOT_SIMULATE_BROWSER", "true")
    monkeypatch.delenv("CLAIMPILOT_PUBLIC_API_BASE", raising=False)
    client = TestClient(app)
    with client.stream(
        "POST",
        "/api/run/stream",
        json={"fixture": "oakland_snap", "dry_run": False, "max_steps": 60},
    ) as resp:
        assert resp.status_code == 200
        blob = resp.read().decode().strip()
    lines = [ln for ln in blob.split("\n") if ln.strip()]
    phases = []
    trace_rows = 0
    for ln in lines:
        obj = json.loads(ln)
        phases.append(obj.get("phase"))
        if obj.get("phase") == "trace":
            trace_rows += 1
    assert "start" in phases
    assert "session" in phases
    assert "final" in phases
    assert trace_rows >= 1
    si, se_i, fi = phases.index("start"), phases.index("session"), phases.index("final")
    assert si < se_i < fi


def test_ndjson_stream_dry_final_only() -> None:
    client = TestClient(app)
    with client.stream(
        "POST",
        "/api/run/stream",
        json={"fixture": "oakland_snap", "dry_run": True},
    ) as resp:
        assert resp.status_code == 200
        lines = [ln for ln in resp.read().decode().strip().split("\n") if ln.strip()]

    assert len(lines) == 1
    assert json.loads(lines[0])["phase"] == "final"


def test_ndjson_stream_missing_key_reports_error(monkeypatch) -> None:
    monkeypatch.setenv("TZAFON_API_KEY", "")
    monkeypatch.delenv("CLAIMPILOT_SIMULATE_BROWSER", raising=False)
    monkeypatch.delenv("CLAIMPILOT_PUBLIC_API_BASE", raising=False)
    client = TestClient(app)
    with client.stream(
        "POST",
        "/api/run/stream",
        json={"fixture": "oakland_snap", "dry_run": False},
    ) as resp:
        blob = resp.read().decode().strip()

    row = json.loads(blob.split("\n")[0])
    assert row["phase"] == "error"


def test_post_run_dry_shape() -> None:
    client = TestClient(app)
    r = client.post("/api/run", json={"fixture": "oakland_snap", "dry_run": True})
    assert r.status_code == 200
    body = r.json()
    assert "brief" in body and "run" in body
    assert body["run"]["step_count"] == 0
    assert body["run"]["stopped_because"] == "dry_run_preview"
