from __future__ import annotations

from claimpilot.contracts import AgentBrief, PersonaFixture

# California BenefitsCal portal (SNAP / related programs) — use apex ``benefitscal.com``.
DEFAULT_CA_SNAP_CALFRESH_ENTRY = "https://benefitscal.com/Public/login?lang=en"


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


def render_cua_user_text(
    brief: AgentBrief,
    *,
    portal_login_username: str | None = None,
    portal_login_password: str | None = None,
    login_prefilled_by_playwright: bool = False,
) -> str:
    """First-turn user block for the Responses API (goal + guardrails + hints)."""

    lines: list[str] = []

    if brief.goal_entry_url is not None:
        dest = str(brief.goal_entry_url).strip()
        lines += [
            f"The browser harness targets {dest}; do not stall on unrelated placeholder domains.",
            (
                "Use that URL as your first navigation. The operator starts you at (or routed "
                "to) the BenefitsCal sign-in screen on this flow—stay anchored at "
                f"{dest} (county/host). Do not substitute unrelated domains, search wrappers, "
                "or getcalfresh.org unless the operator says otherwise."
            ),
            "Use computer_use on every turn until the workflow needs human input.",
            "",
            "Sign-in screen (before any intake or application screens):",
            (
                "- BenefitsCal Lift UX: card ``.ux-login-card``; email uses "
                "``input[model=\"userID\"]`` (label Email); password "
                "``input[model=\"password\"]``; submit ``button#login`` (Log In). "
                "Lift field ids are dynamic—use model= or button id, not raw id=."
            ),
            (
                "- Expect a login UI with Username and Password fields (labels may vary: "
                "User ID, email, Password). "
                "If instead you unmistakably see a signed-in session (dashboard, application "
                "lists), skip entering credentials."
            ),
            (
                "- When credential values are listed below: focus the username field—type "
                "the username there; focus the password field—type the password there. "
                "Do not paste the password into the username box or confuse the fields. "
                "Submit with the site's Sign in / Log in button once both fields match these "
                "instructions."
            ),
            (
                "- If multi-factor kicks in—SMS, email OTP, Authenticator backup, CAPTCHA—or "
                "any step that asks for a verification/security code not supplied here: STOP. "
                "Use terminate and ask the operator in plain English for the verification "
                "code (say which channel—text vs email). "
                "Never guess codes, recycle old codes, or skip identity checks."
            ),
            (
                "- If credentials are absent from these instructions yet the portal requires "
                "them, STOP with terminate and ask the operator for username/password."
            ),
            (
                "- Pointing discipline until login succeeds: one purposeful action per step; "
                "avoid hovering wander, stray clicks near inputs, carousel dots, banners—unless "
                "dismissing a blocker."
            ),
            (
                "- Input fields look bordered (under labels like Username, Password). "
                "Place clicks on the midpoint INSIDE those editable rectangles—never on stray "
                "blank page areas, unrelated links, logos, footers."
            ),
            (
                "- When the tool allows it: prefer point_and_type—a single anchored coordinate "
                "on each input midpoint plus the credential text—in one structured action—to "
                "reduce misplaced clicks versus click-then-drifting-type splits."
            ),
            (
                "- If only click+type chains exist: first click cleanly inside Username’s box "
                "then type; then click inside Password’s box then type; then one click on Sign in. "
                "Do not scatter extra clicks between those steps."
            ),
            (
                "- If the credential block is scrolled off-screen: modest scroll vertically until "
                "both boxes are readable; dismiss cookie/consent covers with one deliberate "
                "Accept/Continue—not random page hits."
            ),
            "",
        ]

    if login_prefilled_by_playwright:
        lines += [
            "",
            "Automation note — Playwright already attempted to fill BOTH email (userID) and "
            "password, then click Log In, via DOM locators. Treat the current viewport as "
            "post-submit unless fields "
            "are still empty or an error banner is visible. If login succeeded or MFA is shown, "
            "do not re-type credentials unless the form clearly reset. If seed failed, use "
            "computer_use to complete login with the credentials below.",
            "",
        ]

    lines += [
        brief.goal_description.strip(),
        "",
        "Hard constraints you must follow:",
    ]
    for c in brief.hard_constraints:
        lines.append(f"- {c}")

    u = (portal_login_username or "").strip()
    p = (portal_login_password or "").strip()
    if u and p:
        lines += [
            "",
            "BenefitsCal / portal sign-in (TEST credentials from operator environment):",
            f"- Email / user id (type here): {u}",
            f"- Password (type here): {p}",
            (
                "You must enter BOTH values before Log In: first the Email / user id field "
                "(``model=\"userID\"``), then the Password field (``model=\"password\"``)—never "
                "submit with only one field filled. Order: email → password → Log In button."
            ),
            (
                "Typing order for computer_use: click Email, type full username/email, click "
                "Password, type full password, then one click on Log In. Use point_and_type per "
                "field when possible."
            ),
            (
                "Starting at the login form: both fields must contain the exact strings above "
                "before submit. Continue after auth succeeds—or stop at MFA per the rules above."
            ),
            (
                "Use them only on the official BenefitsCal / county flow for this session; "
                "never reuse them elsewhere."
            ),
        ]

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
            "If you are authenticated and no MFA step is blocking you, proceed with eligibility "
            "and application screens per goal_description—but still stop before final submit."
        ),
        "",
        (
            f"When required data is missing from intake, unknown_field_policy="
            f"{brief.unknown_field_policy!r}: pause and surface missing fields "
            f"instead of inventing answers."
        ),
        "",
        (
            "Final guardrail — final filing is out-of-bounds: end on preview/review; "
            "never complete submit."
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
        (
            "Login screen first: the entry URL should land on sign-in. Unless the viewport "
            "already shows a signed-in session, complete username and password fields (values "
            "from operator instructions when provided) before any application or intake steps."
        ),
        (
            "Pointer economy on login: few clicks—center inside each bordered input rectangle; "
            "prefer point-and-type over exploratory mouse choreography."
        ),
        (
            "MFA / verification codes: never fabricate OTPs or security codes. If the portal "
            "requests one (SMS, email, authenticator): stop via terminate and ask the operator "
            "to provide the current code."
        ),
        (
            "Do not legally transmit or finalize the application: never click controls whose "
            "primary effect is Submit, Send application, Sign and submit / E-sign, "
            "Place signature, Confirm & file, Finish application, Transmit, "
            "Certify/submit for processing, nor any equivalent that files the packet "
            "with an agency."
        ),
        (
            "When you reach an application summary, review answers, ready-to-submit, or "
            "authorization step meant for filing, STOP. Use terminate with a concise recap "
            "(what was filled in, what's left); do not press any filing/submission button."
        ),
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
        "Treat the BenefitsCal login screen as the starting point unless already authenticated: "
        "enter credentials in the Username and Password fields when supplied, resolve MFA "
        "by asking the operator for verification codes—then move through SNAP-style screening, "
        "using intake values where appropriate. Stop at summary/review; filing is human-only."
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
