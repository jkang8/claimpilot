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
    playwright_portal_validation: list[str] | None = None,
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
                "- BenefitsCal labels the fields **Email** and **Password** (same inputs as "
                "``model=\"userID\"`` / ``model=\"password\"``). Other portals may say User ID; "
                "still map operator username to the email/username box only."
            ),
            (
                "- When credential values are listed below: focus the Email field—type the "
                "username/email there; focus the Password field—type the password there. "
                "Do not paste the password into the email box or confuse the fields. "
                "Submit once with the **Log In** inside the login card (``button#login``)—not "
                "the header nav duplicate, which may not submit this form."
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
                "- Input fields sit under labels Email and Password inside ``.ux-login-card``. "
                "Place clicks on the midpoint INSIDE those rectangles. If ``.ux-error-msg`` "
                "appears under a field, fix that field first (e.g. valid email format) before "
                "re-submitting."
            ),
            (
                "- When the tool allows it: prefer point_and_type—a single anchored coordinate "
                "on each input midpoint plus the credential text—in one structured action—to "
                "reduce misplaced clicks versus click-then-drifting-type splits."
            ),
            (
                "- If only click+type chains exist: click inside the Email field then type; then "
                "the Password field then type; then one click on ``button#login`` (Log In). "
                "Do not scatter extra clicks between those steps."
            ),
            (
                "- If the credential block is scrolled off-screen: modest scroll vertically until "
                "both boxes are readable; dismiss cookie/consent covers with one deliberate "
                "Accept/Continue—not random page hits."
            ),
            (
                "- Apply flow — **Application Process Overview** (h1 like \"Ready to do this? "
                "Here's how it works.\"): click **BEGIN** once — ``button.ux-btn-primary`` "
                "labeled BEGIN (often near ``#beginBtn``) — not header nav or external links."
            ),
            (
                "- Apply flow — **Helpful Tips** (page title \"Tips to Fill out an Application\", "
                "or h1 ``#helpful_header`` \"Helpful Tips\"): informational only. The real control "
                "is **Next** at the **bottom** of the page in ``.ux-btn-group-nxt-summary`` — "
                "``button.ux-btn-primary`` with ``name=\"common_continue\"`` (right side, next to "
                "the back chevron). Ignore the decorative **Next** styling mid-page in tip cards; "
                "it is not the submit control. Click the bottom **Next** once to continue. "
                "This is not agency filing."
            ),
            (
                "- Apply flow — **What's your name?** (title often \"Name Information\", "
                "First Name ``#text1`` and Last Name ``#text3`` required, 30 characters max each): "
                "**When this screen appears**, immediately ask the operator in chat for their legal "
                "**first name** and **last name** to type here—wait for their reply **before** "
                "filling the portal (do not invent names; for this demo do not silently pull from "
                "intake/display name—always get an explicit chat reply on this screen). Then enter "
                "what they gave into ``#text1`` / ``#text3``, then footer **Next** "
                "(``common_continue``) only. Never **Submit**, **Send application**, "
                "**Sign and submit**, or filing controls."
            ),
            (
                "- Inside the multi-step wizard: after filling fields, scroll so the **bottom** "
                "action bar is visible and click **Next** there (``common_continue`` when present); "
                "**Back** is the chevron ``ux-button-icon`` on the left of that bar — not final "
                "submit. On unknown required fields, terminate and ask the operator; never invent "
                "SSNs, A-numbers, or income."
            ),
            "",
        ]

    if login_prefilled_by_playwright:
        lines += [
            "",
            "Automation note — Playwright already attempted hover, click, and keystroke entry "
            "into email (userID) and password, then Log In, via DOM locators. Treat the current "
            "viewport as post-submit unless fields are still empty or an error banner is visible. "
            "If login succeeded or MFA is shown, do not re-type credentials unless the form "
            "clearly reset. If seed failed, use computer_use to complete login with the "
            "credentials below.",
            "",
        ]

    if playwright_portal_validation:
        lines += [
            "",
            (
                "Portal validation (scraped after the automated login attempt on the sign-in "
                "screen)—treat this copy as the guide for what the site still needs: which field "
                "is missing, invalid, or must be corrected. Use computer_use to satisfy exactly "
                "what the message calls for, then the operator credentials from below when "
                "appropriate."
            ),
        ]
        for msg in playwright_portal_validation:
            lines.append(f"- {msg}")
        lines.append("")

    lines += [
        brief.goal_description.strip(),
        "",
        "Workflow (execute in this order):",
        "1. Land on the portal entry URL; complete sign-in when credentials are provided below.",
        (
            "2. If the portal requests MFA / verification (SMS, email OTP, authenticator, CAPTCHA): "
            "stop via terminate and ask the operator for the current code — never guess or reuse "
            "old codes."
        ),
        (
            "3. After authentication, clear informational gates (**BEGIN**, **Helpful Tips** → "
            "**Next**); language preferences may already be handled by automation—then work "
            "application screens using mapped fields. **On What's your name?, ask in chat for "
            "first and last name as soon as you see that screen, wait for the reply, then fill and "
            "footer Next only.** While progressing, never click agency **Submit** / "
            "**Send application** / e-sign-and-file—only wizard **Next** until step 4. Respect "
            "unknown_field_policy when data is missing (terminate and ask the operator)."
        ),
        (
            "4. Stop at preview or review — never final submit, e-sign, transmit, or send the "
            "application to the agency."
        ),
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
                "Strict sequence: (1) Put the username/email value into the Email input only—"
                "``input[model=\"userID\"]``. (2) Put the password into the Password input only—"
                "``input[model=\"password\"]``. (3) Click ``button#login`` (Log In in the card)—"
                "only after both fields hold the exact strings above. Never swap fields, never "
                "submit half-filled, never use the header Log In if it is not the card button."
            ),
            (
                "For computer_use: click Email field → enter full email/username; click Password "
                "→ enter full password; click ``button#login`` once. Prefer point_and_type per "
                "field if available."
            ),
            (
                "After submit, continue if authenticated—or stop at MFA per the rules above."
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
            "already shows a signed-in session, complete Email and Password (operator values) "
            "before any application or intake steps."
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
            "BenefitsCal **What's your name?**: as soon as that screen is visible, ask the operator "
            "in chat for legal first and last name and wait for their reply before typing into the "
            "form—never invent names."
        ),
        (
            "Do not click **Submit**, **Send application**, **Sign and submit**, or any control "
            "that files or transmits the packet—only use section **Next** (``common_continue``) "
            "until you must stop at review per other constraints."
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
        "enter credentials in the Email and Password fields when supplied, resolve MFA "
        "by asking the operator for verification codes—then advance past apply intro screens "
        "(**BEGIN** on overview, **Next** on Helpful Tips). "
        "When you reach **What's your name?**, immediately ask the operator in chat for legal "
        "first and last name, wait for their reply, then enter those into First Name and Last "
        "Name and footer **Next** only—never **Submit** or **Send application**. "
        "Continue through SNAP-style questions using intake where appropriate; pause with terminate "
        "for any other required field not in intake. Stop at summary/review; filing is human-only."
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
