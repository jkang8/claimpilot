"""Emit JSON Schema for contract models (stderr for humans, stdout = JSON envelope)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from claimpilot.contracts import AgentBrief, PersonaFixture, RunResult


def main() -> None:
    schemas = {
        "PersonaFixture": PersonaFixture.model_json_schema(),
        "AgentBrief": AgentBrief.model_json_schema(),
        "RunResult": RunResult.model_json_schema(),
    }
    out_arg = sys.argv[1] if len(sys.argv) > 1 else ""
    payload = json.dumps(schemas, indent=2)

    if out_arg:
        Path(out_arg).write_text(payload + "\n", encoding="utf-8")
        print(f"Wrote schemas to {out_arg}", file=sys.stderr)
    else:
        sys.stdout.write(payload + "\n")


if __name__ == "__main__":
    main()
