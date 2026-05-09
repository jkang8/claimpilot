from __future__ import annotations

from claimpilot.contracts import AgentBrief, PersonaFixture


def render_cua_user_text(brief: AgentBrief) -> str:
    """First-turn user block for the Responses API (goal + guardrails + hints)."""

    lines: list[str] = [
        brief.goal_description.strip(),
        "",
        "Hard constraints you must follow:",
    ]
    for c in brief.hard_constraints:
        lines.append(f"- {c}")

    if brief.field_mapping:
        lines += [
            "",
            "Intake values to prefer when the portal asks for equivalents:",
        ]
        for k, v in sorted(brief.field_mapping.items()):
            lines.append(f"- {k}: {v}")

    lines += [
        "",
        (
            f"When required data is missing from intake, unknown_field_policy="
            f"{brief.unknown_field_policy!r}: pause and surface missing fields "
            f"instead of inventing answers."
        ),
    ]
    return "\n".join(lines)


def build_agent_brief(
    persona: PersonaFixture,
    *,
    portal_entry_url: str | None = None,
) -> AgentBrief:
    """Map a persona fixture to an AgentBrief (golden-path oriented, demo-safe)."""

    programs = ", ".join(persona.programs_of_interest) or "(unspecified)"
    location_parts = [p for p in (persona.city, persona.county, persona.state) if p]
    location = ", ".join(location_parts) if location_parts else persona.state

    constraints = [
        "Do not complete any legally binding final application submit or e-signature.",
        (
            "Prefer pausing over inventing incomes, SSNs, alien numbers, "
            "or program-specific identifiers."
        ),
        (
            "If the portal diverges from the known happy path for "
            f"{programs} in {location}, stop and summarize."
        ),
    ]

    mapping: dict[str, str] = {"state": persona.state}
    if persona.county:
        mapping["county"] = persona.county
    if persona.city:
        mapping["city"] = persona.city
    if persona.estimated_monthly_income_usd is not None:
        mapping["estimated_monthly_income_usd"] = str(int(persona.estimated_monthly_income_usd))

    hh = len(persona.household_members)
    mapping["household_member_count"] = str(hh)

    goal_description = (
        f"Assist {persona.display_name}'s eligibility workflow for programs: {programs}. "
        f"Household: {hh} member(s); state {persona.state}. "
        "Progress through informational and application screens typical of SNAP screening "
        "in BenefitsCal-like flows, entering intake values where fields match expectations, "
        "stopping before any binding submit."
    )

    return AgentBrief(
        goal_entry_url=portal_entry_url,
        goal_description=goal_description,
        hard_constraints=constraints,
        field_mapping=mapping,
        unknown_field_policy="pause",
    )
