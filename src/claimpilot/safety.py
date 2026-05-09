from __future__ import annotations

from collections.abc import Iterable

DEFAULT_BLOCKED_URL_FRAGMENTS: tuple[str, ...] = (
    "submit-application",
    "sign-and-submit",
    "final-submit",
    "/submit",
    "e-sign",
    "esign",
    "confirmation",
)


def normalize_fragments(extra: Iterable[str] | None) -> tuple[str, ...]:
    out: list[str] = list(DEFAULT_BLOCKED_URL_FRAGMENTS)
    if extra:
        out.extend(extra)
    return tuple({f.strip().lower() for f in out if f and f.strip()})


def url_matches_blocked_fragments(url: str, fragments: Iterable[str]) -> tuple[bool, str | None]:
    lower = url.lower()
    for frag in fragments:
        if frag in lower:
            return True, frag
    return False, None
