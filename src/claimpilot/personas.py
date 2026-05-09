from __future__ import annotations

import json
from pathlib import Path

from claimpilot.contracts import PersonaFixture

__all__ = ["load_persona_fixture"]


def load_persona_fixture(path: str | Path) -> PersonaFixture:
    raw = Path(path).read_text(encoding="utf-8")
    data = json.loads(raw)
    return PersonaFixture.model_validate(data)
