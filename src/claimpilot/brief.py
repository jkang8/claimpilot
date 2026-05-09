from __future__ import annotations

from claimpilot.contracts import AgentBrief, PersonaFixture

# California BenefitsCal portal (SNAP / related programs) — use apex ``benefitscal.com``.
DEFAULT_CA_SNAP_CALFRESH_ENTRY = "https://benefitscal.com/"


def resolve_portal_entry_url(
    persona: PersonaFixture,
    portal_override: str | None,
) -> str | None:
    """Use an explicit portal when provided; else pick a demo-safe default where obvious."""

    raw = (portal_override or "").strip()
    if raw:
        return raw
    st = persona.state.strip().upper()
    if len(st) != 2:
        return None
    if st != "CA":
        return None
    progs = {p.strip().lower() for p in persona.programs_of_interest}
    if progs & {"snap", "calfresh", "cal fresh"}:
        return DEFAULT_CA_SNAP_CALFRESH_ENTRY
    return None


def render_cua_user_text(brief: AgentBrief) -> str:
    """First-turn user block for the Responses API (goal + guardrails + hints)."""

    lines: list[str] = []

    if brief.goal_entry_url is not None:
        dest = str(brief.goal_entry_url).strip()
        lines += [
            f"The browser harness targets {dest}; do not stall on unrelated placeholder domains.",
            (
                "Open that URL as the first meaningful navigation step and "
                "stay on BenefitsCal-equivalent County flows anchored at "
                f"{dest} — do not substitute getcalfresh.org, unrelated "
                "search results, or third-party wrappers as the landing "
                "experience unless the operator says so."
            ),
            "Use computer_use on every turn until the workflow needs human input.",
            "",
        ]

    lines += [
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

    if brief.user_answers:
        lines += ["", "User-provided answers to questions raised during a prior run:"]
        for label, answer in brief.user_answers.items():
            lines.append(f"- {label}: {answer}")

    return "\n".join(lines)


def build_agent_brief(
    persona: PersonaFixture,
    *,
    portal_entry_url: str | None = None,
    user_answers: dict[str, str] | None = None,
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
        "on the BenefitsCal portal (benefitcal.com flows), entering intake values where "
        "fields match expectations, "
        "stopping before any binding submit."
    )

    resolved_entry = resolve_portal_entry_url(persona, portal_entry_url)

    return AgentBrief(
        goal_entry_url=resolved_entry,
        goal_description=goal_description,
        hard_constraints=constraints,
        field_mapping=mapping,
        unknown_field_policy="pause",
        user_answers=user_answers or {},
    )
