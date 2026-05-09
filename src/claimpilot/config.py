from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Loads from environment and project `.env` (gitignored)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    tzafon_api_key: str = ""
    kernel_api_key: str | None = None
    kernel_project: str | None = None
    anthropic_api_key: str | None = None
