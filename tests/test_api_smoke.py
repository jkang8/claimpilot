from fastapi.testclient import TestClient

from claimpilot.api.main import app


def test_health_ok() -> None:
    client = TestClient(app)
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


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


def test_post_run_dry_shape() -> None:
    client = TestClient(app)
    r = client.post("/api/run", json={"fixture": "oakland_snap", "dry_run": True})
    assert r.status_code == 200
    body = r.json()
    assert "brief" in body and "run" in body
    assert body["run"]["step_count"] == 0
    assert body["run"]["stopped_because"] == "dry_run_preview"
