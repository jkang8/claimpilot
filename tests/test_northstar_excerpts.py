"""Northstar response parsing helpers."""

from claimpilot.cua_loop import no_computer_call_questions, northstar_assistant_text_chunks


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
    assert len(qs) == 2
    assert "computer_use action" in qs[0].lower()
    assert "household size" in qs[1]


def test_no_computer_call_fallback_when_empty_output() -> None:
    rsp = _Rsp([])
    qs = no_computer_call_questions(rsp)
    assert len(qs) == 1
    assert "no assistant text" in qs[0].lower()
