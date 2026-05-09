"""In-process Kernel browser handles kept alive while the UI collects an MFA code (demo API)."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class HeldKernelBrowser:
    """Enough context to run ``playwright.execute``, resume CUA, and delete the browser."""

    kernel: Any
    browser_id: str
    viewport: tuple[int, int]
    endpoints: dict[str, str]


_lock = threading.Lock()
_pending: dict[str, HeldKernelBrowser] = {}


def hold_browser_for_mfa(
    session_id: str,
    kernel: Any,
    browser_id: str,
    viewport: tuple[int, int],
    endpoints: dict[str, str] | None = None,
) -> None:
    eps = dict(endpoints or {})
    with _lock:
        _pending[session_id] = HeldKernelBrowser(
            kernel=kernel,
            browser_id=browser_id,
            viewport=viewport,
            endpoints=eps,
        )


def peek_held(session_id: str) -> HeldKernelBrowser | None:
    with _lock:
        return _pending.get(session_id)


def pop_held(session_id: str) -> HeldKernelBrowser | None:
    with _lock:
        return _pending.pop(session_id, None)
