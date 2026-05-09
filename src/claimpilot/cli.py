"""Typer CLI (`claimpilot …`)."""

from __future__ import annotations

import logging
from pathlib import Path

import typer

from claimpilot.brief import build_agent_brief, render_cua_user_text
from claimpilot.config import Settings, cua_portal_credentials_kwargs, kernel_browser_run_kwargs
from claimpilot.cua_loop import run_browser_cua_loop
from claimpilot.personas import load_persona_fixture

app = typer.Typer(no_args_is_help=True, help="ClaimPilot — benefit portal automation prototype")


@app.command("brief")
def brief_show(
    fixture_path: Path = typer.Option(
        ...,
        "--fixture",
        "-f",
        exists=True,
        dir_okay=False,
        readable=True,
        path_type=Path,
        help="Persona JSON fixture (see fixtures/).",
    ),
    portal_url: str | None = typer.Option(
        None,
        "--portal-url",
        help="Optional portal entry URL stored on the AgentBrief for later CUA runs.",
    ),
) -> None:
    persona = load_persona_fixture(fixture_path)
    agent_brief = build_agent_brief(persona, portal_entry_url=portal_url)
    typer.echo(agent_brief.model_dump_json(indent=2))


@app.command("render-cua")
def render_cua(
    fixture_path: Path = typer.Option(..., "--fixture", "-f", exists=True, path_type=Path),
    portal_url: str | None = typer.Option(None, "--portal-url"),
) -> None:
    """Print the first-turn CUA instruction payload (text only, no API calls)."""

    persona = load_persona_fixture(fixture_path)
    agent_brief = build_agent_brief(persona, portal_entry_url=portal_url)
    cred = cua_portal_credentials_kwargs(Settings())
    typer.echo(render_cua_user_text(agent_brief, **cred))


@app.command("run-cua")
def run_cua(
    fixture_path: Path = typer.Option(..., "--fixture", "-f", exists=True, path_type=Path),
    portal_url: str | None = typer.Option(
        None,
        "--portal-url",
        help="Override brief goal_entry_url and initial navigation target.",
    ),
    entry_url_override: str | None = typer.Option(
        None,
        "--entry-url",
        help=(
            "Only override navigation (not persisted on AgentBrief); "
            "useful when you want a benign smoke URL different from the brief."
        ),
    ),
    max_steps: int = typer.Option(60, "--max-steps", help="Safety cap on model actions."),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Print brief + instruction text and exit without calling Lightcone.",
    ),
) -> None:
    """Run the Lightcone browser + Northstar CUA loop (burns API credits)."""

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    if max_steps < 1:
        typer.secho("--max-steps must be >= 1", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)

    persona = load_persona_fixture(fixture_path)
    agent_brief = build_agent_brief(persona, portal_entry_url=portal_url)

    settings = Settings()
    cred = cua_portal_credentials_kwargs(settings)

    if dry_run:
        typer.echo("--- AgentBrief (JSON) ---")
        typer.echo(agent_brief.model_dump_json(indent=2))
        typer.echo("\n--- CUA user text ---\n")
        typer.echo(render_cua_user_text(agent_brief, **cred))
        return
    key = settings.tzafon_api_key.strip()
    if not key:
        typer.secho("TZAFON_API_KEY missing in environment / .env", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)

    from tzafon import Lightcone

    client = Lightcone(api_key=key)
    result = run_browser_cua_loop(
        client,
        agent_brief,
        entry_url_override=entry_url_override,
        max_steps=max_steps,
        emit=typer.echo,
        **kernel_browser_run_kwargs(settings),
        **cred,
    )
    typer.echo(result.model_dump_json(indent=2))


def main() -> None:
    app()


if __name__ == "__main__":
    main()
