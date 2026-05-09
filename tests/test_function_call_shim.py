"""Northstar Responses sometimes returns ``function_call`` instead of ``computer_call``."""

import json
from types import SimpleNamespace

from claimpilot.cua_loop import (
    _computer_from_function_call_item,
    _find_computer_call,
)


def test_function_call_computer_use_click_coerces() -> None:
    fc = SimpleNamespace(
        type="function_call",
        name="computer_use",
        arguments='{"action": {"type": "click", "x": 3, "y": 7}}',
        call_id="cc_test_1",
        pending_safety_checks=[],
    )
    shim = _computer_from_function_call_item(fc)
    assert shim is not None
    assert shim.call_id == "cc_test_1"
    assert shim.action.type == "click"
    assert shim.action.x == 3 and shim.action.y == 7


def test_find_prefers_native_computer_call_when_both_present() -> None:
    native = SimpleNamespace(type="computer_call", call_id="n1")
    fc = SimpleNamespace(
        type="function_call",
        name="computer_use",
        arguments='{"action": {"type": "click", "x": 1, "y": 2}}',
        call_id="f1",
    )
    rsp = SimpleNamespace(output=[native, fc])
    assert _find_computer_call(rsp) is native


def test_function_call_flat_action_payload() -> None:
    fc = SimpleNamespace(
        type="function_call",
        name="computer",
        arguments='{"type": "type", "text": "hi"}',
        call_id="cc2",
        pending_safety_checks=[],
    )
    shim = _computer_from_function_call_item(fc)
    assert shim is not None
    assert shim.action.type == "type"
    assert shim.action.text == "hi"


def test_arguments_dict_with_deep_nested_action() -> None:
    fc = SimpleNamespace(
        type="function_call",
        name="computer_use",
        arguments={"ignored": {"action": {"type": "click", "x": 9, "y": 2}}},
        call_id="cc_deep",
        pending_safety_checks=[],
    )
    shim = _computer_from_function_call_item(fc)
    assert shim is not None
    assert shim.action.x == 9 and shim.action.type == "click"


def test_double_json_encoded_arguments_string() -> None:
    inner = json.dumps({"action": {"type": "click", "x": 1, "y": 8}})
    payload = json.dumps(inner)
    fc = SimpleNamespace(
        type="function_call",
        name="computer_use",
        arguments=payload,
        call_id="cc_enc",
        pending_safety_checks=[],
    )
    shim = _computer_from_function_call_item(fc)
    assert shim is not None
    assert shim.call_id == "cc_enc"
    assert shim.action.y == 8


def test_fallback_call_id_on_id_field() -> None:
    fc = SimpleNamespace(
        type="function_call",
        name="computer_use",
        arguments='{"action": {"type": "wait"}}',
        id="toolu_fallback",
        call_id="",
        pending_safety_checks=[],
    )
    shim = _computer_from_function_call_item(fc)
    assert shim is not None
    assert shim.call_id == "toolu_fallback"
