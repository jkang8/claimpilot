from pathlib import Path

from claimpilot.brief import build_agent_brief, render_cua_user_text
from claimpilot.config import Settings
from claimpilot.contracts import RunResult
from claimpilot.personas import load_persona_fixture
from claimpilot.safety import normalize_fragments, url_matches_blocked_fragments

ROOT = Path(__file__).resolve().parents[1]


def test_load_fixture_and_agent_brief() -> None:
    p = ROOT / "fixtures" / "oakland_snap.json"
    persona = load_persona_fixture(p)
    brief = build_agent_brief(persona)
    assert "SNAP" in brief.goal_description
    assert any("submit" in c.lower() for c in brief.hard_constraints)
    assert persona.state == "CA"
    assert brief.goal_entry_url is not None
    assert "benefitcal" in str(brief.goal_entry_url).lower()


def test_settings_explicit_values() -> None:
    """Construct without relying on workstation .env."""
    s = Settings(
        tzafon_api_key="",
        kernel_api_key=None,
        kernel_project="demo-scope",
        anthropic_api_key=None,
    )
    assert s.kernel_project == "demo-scope"
    assert isinstance(s.tzafon_api_key, str)


def test_render_cua_includes_constraints() -> None:
    p = ROOT / "fixtures" / "oakland_snap.json"
    persona = load_persona_fixture(p)
    brief = build_agent_brief(persona)
    text = render_cua_user_text(brief)
    assert "browser harness targets" in text.lower()
    assert "benefitcal" in text.lower()
    assert "computer_use on every turn" in text.lower()
    assert "Hard constraints" in text
    assert "SNAP" in text


def test_blocked_url_fragments() -> None:
    frags = normalize_fragments(["/custom-final"])
    hit, matched = url_matches_blocked_fragments("https://example.test/app/submit?x=1", frags)
    assert hit and matched == "/submit"
    custom_hit, custom_matched = url_matches_blocked_fragments(
        "https://example.test/custom-final/review", frags
    )
    assert custom_hit and custom_matched == "/custom-final"


def test_run_result_roundtrip_json() -> None:
    rr = RunResult(
        step_count=3,
        stopped_because="submit_gate",
        fields_touched={"household_member_count": "3"},
        questions_for_user=["Upload proof of income"],
    )
    body = rr.model_dump_json()
    assert RunResult.model_validate_json(body).stopped_because == "submit_gate"
