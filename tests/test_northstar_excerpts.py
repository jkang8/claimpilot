"""Northstar response parsing helpers."""

from types import SimpleNamespace

from claimpilot.cua_loop import (
    _log_assistant_messages,
    no_computer_call_questions,
    northstar_assistant_text_chunks,
)


class _Blk:
    def __init__(self, text: str) -> None:
        self.text = text


class _Msg:
    def __init__(self, blocks: list[_Blk]) -> None:
        self.type = "message"
        self.content = blocks


class _Rsp:
    def __init__(self, output: list[object]) -> None:
        self.output = output


def test_chunks_from_message_blocks() -> None:
    rsp = _Rsp([_Msg([_Blk("  "), _Blk("Hello from Northstar."), _Blk("Second line.")])])
    assert northstar_assistant_text_chunks(rsp) == ["Hello from Northstar.", "Second line."]


def test_no_computer_call_questions_includes_excerpts() -> None:
    rsp = _Rsp([_Msg([_Blk("I need the household size before continuing.")])])
    qs = no_computer_call_questions(rsp)
    blob = "\n".join(qs).lower()
    assert "computer_use action" in blob
    assert "household size" in blob
    assert any("message" in q.lower() or "response.output types" in q.lower() for q in qs[1:])


def test_no_computer_call_fallback_when_empty_output() -> None:
    rsp = _Rsp([])
    qs = no_computer_call_questions(rsp)
    assert len(qs) >= 2
    assert any("no assistant text" in q.lower() for q in qs)
    assert any("empty" in q.lower() for q in qs)


def test_chunks_from_output_text_and_refusal_dicts() -> None:
    rsp = _Rsp(
        [
            SimpleNamespace(
                type="message",
                content=[
                    {"type": "output_text", "text": "Continuing.", "annotations": []},
                    {"type": "refusal", "refusal": "I will not automate that site further."},
                ],
            )
        ]
    )

    chunks = northstar_assistant_text_chunks(rsp)
    assert "Continuing." in chunks[0]
    assert any("model refusal" in c for c in chunks)
    assert "automate that site" in "\n".join(chunks)


def test_refusal_logged_as_distinct(monkeypatch) -> None:
    seen: list[tuple[str, str]] = []

    def fake_info(msg: str, *args: object) -> None:
        seen.append((msg, str(args[0]) if args else ""))

    monkeypatch.setattr("claimpilot.cua_loop.log.info", fake_info)
    rsp = _Rsp([SimpleNamespace(type="message", content=[{"type": "refusal", "refusal": "no."}])])
    _log_assistant_messages(rsp)
    assert any("refusal" in m for m, _ in seen)
