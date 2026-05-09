"""v1 interchange types: persona intake → AgentBrief → automation → RunResult.

Source of truth is these Pydantic models. Export JSON Schema for docgen or FFI:

    uv run python -m claimpilot.export_schemas
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl

__all__ = [
    "AgentBrief",
    "HouseholdMember",
    "PersonaFixture",
    "RunResult",
    "UnknownFieldPolicy",
]

UnknownFieldPolicy = Literal["pause", "guess_from_mapping", "skip"]


class HouseholdMember(BaseModel):
    role: str = Field(description="e.g. applicant, spouse, dependent")
    age: int | None = Field(default=None, ge=0, le=120)


class PersonaFixture(BaseModel):
    """Structured intake fixture (demo / tests)."""

    id: str
    display_name: str
    state: str = Field(description="Two-letter USPS state code preferred", max_length=2)
    county: str | None = None
    city: str | None = None
    household_members: list[HouseholdMember]
    estimated_monthly_income_usd: float | None = Field(default=None, ge=0)
    programs_of_interest: list[str] = Field(default_factory=list)
    notes: str | None = None


class AgentBrief(BaseModel):
    """Instructions for the browser / CUA loop."""

    goal_entry_url: HttpUrl | None = Field(
        default=None,
        description="Landing URL when known (portal-specific).",
    )
    goal_description: str = Field(
        ...,
        description="Plain-language objective for the agent (golden path wording).",
    )
    hard_constraints: list[str] = Field(
        default_factory=list,
        description='e.g. "Never click Confirm application / Submit final"',
    )
    field_mapping: dict[str, str] = Field(
        default_factory=dict,
        description=(
            'Our schema keys → probable portal labels '
            '(e.g. household_size → "Household size")'
        ),
    )
    unknown_field_policy: UnknownFieldPolicy = "pause"
    user_answers: dict[str, str] = Field(
        default_factory=dict,
        description="User-provided answers from a prior paused run (label → answer).",
    )
    blocked_url_fragments: list[str] = Field(
        default_factory=list,
        description=(
            "If navigate() targets a URL whose path/query contains any of these "
            "case-insensitive substrings, the loop stops (submit-risk guardrail)."
        ),
    )


class RunResult(BaseModel):
    """Output of an automation attempt (possibly partial)."""

    step_count: int = Field(default=0, ge=0)
    stopped_because: str = Field(
        ...,
        description="Human-readable terminal reason (max_steps, submit_gate, user_pause, …).",
    )
    fields_touched: dict[str, str] = Field(
        default_factory=dict,
        description="Logical field id → value entered (avoid secrets in persisted logs)",
    )
    questions_for_user: list[str] = Field(
        default_factory=list,
        description="Portal requested data we did not have in intake",
    )
    raw_log_path: str | None = Field(
        default=None,
        description="Optional filesystem path to verbose step logs",
    )
    session_id: str | None = Field(
        default=None,
        description="Lightcone computer session id when a browser session was opened.",
    )
    session_endpoints: dict[str, str] | None = Field(
        default=None,
        description="Provider session endpoints (e.g. live view URL) from computers.retrieve().",
    )
    step_events: list[str] = Field(
        default_factory=list,
        description="Per-step action log, e.g. '3:click' for UI trace synthesis.",
    )
    trace_events: list[dict[str, Any]] = Field(
        default_factory=list,
        description=(
            "Structured TraceEvent rows for dashboard (mirror src/types.ts); "
            "when empty the API falls back to step_events-derived actions."
        ),
    )
