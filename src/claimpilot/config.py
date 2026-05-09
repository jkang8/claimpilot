from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve .env relative to this file so it's found regardless of cwd.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_ENV_FILE = _PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Loads from environment and project `.env` (gitignored)."""

    model_config = SettingsConfigDict(
        env_file=(_ENV_FILE, ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    tzafon_api_key: str = ""
    kernel_api_key: str | None = None
    kernel_project: str | None = None
    anthropic_api_key: str | None = None

    # Kernel ``browsers.create(profile=...)``: reuse cookies (e.g. stay logged into BenefitsCal).
    kernel_browser_profile: str | None = None
    # Persist profile when browser deletes: on once to seed login; off for demos.
    kernel_profile_save_changes: bool = False
    # Kernel automatic browser deletion timeout (max ~72h per Kernel docs).
    kernel_browser_timeout_seconds: int = Field(default=7200, ge=60, le=259_200)

    # Optional portal demo login — CUA instructions only; never commit real values.
    test_username: str = ""
    test_password: str = ""
    # Kernel: Playwright fill before Northstar (env ``CLAIMPILOT_PLAYWRIGHT_SEED_LOGIN``).
    playwright_seed_login: bool = Field(
        default=True,
        validation_alias=AliasChoices("CLAIMPILOT_PLAYWRIGHT_SEED_LOGIN", "PLAYWRIGHT_SEED_LOGIN"),
    )
    # One-line JSON logs (``PORTAL_DEBUG …``) + ``_debug`` on POST /api/session/mfa when true.
    debug_portal: bool = Field(
        default=False,
        validation_alias=AliasChoices("CLAIMPILOT_DEBUG_PORTAL"),
    )


def kernel_browser_run_kwargs(settings: Settings) -> dict[str, Any]:
    """Args for ``run_browser_cua_loop`` Kernel path — profile reuse for logged-in demos."""

    return {
        "kernel_api_key": (settings.kernel_api_key or "").strip() or None,
        "kernel_browser_profile": (settings.kernel_browser_profile or "").strip() or None,
        "kernel_profile_save_changes": settings.kernel_profile_save_changes,
        "kernel_browser_timeout_seconds": settings.kernel_browser_timeout_seconds,
        "playwright_seed_login": settings.playwright_seed_login,
    }


def cua_portal_credentials_kwargs(settings: Settings) -> dict[str, str]:
    """When both ``TEST_USERNAME`` and ``TEST_PASSWORD`` are set, pass them into the CUA loop."""

    u = (settings.test_username or "").strip()
    p = (settings.test_password or "").strip()
    if not u or not p:
        return {}
    return {"portal_login_username": u, "portal_login_password": p}
