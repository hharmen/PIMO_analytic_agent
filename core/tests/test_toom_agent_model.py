import json
from types import SimpleNamespace

import pytest

from app.agent.service import _RunState, _handle_tool_call


@pytest.mark.parametrize("arguments", ['{"model": []}', '{"model": "123"}', '[1, 2]'])
def test_non_object_model_does_not_reach_checker(arguments):
    call = SimpleNamespace(function=SimpleNamespace(name="check_behavior", arguments=arguments))
    state = _RunState()

    response = json.loads(_handle_tool_call(call, state))

    assert response["status"] == "MODEL_INVALID"
    assert "JSON-объект" in response["errors"][0]
    assert state.invalid_count == 1
    assert state.model is None
    assert state.check_result is None


def test_invalid_json_without_truncation_reports_parse_error():
    call = SimpleNamespace(function=SimpleNamespace(name="check_behavior", arguments='{"model":'))
    state = _RunState()

    response = json.loads(_handle_tool_call(call, state))

    assert response["status"] == "MODEL_INVALID"
    assert "корректным JSON" in response["errors"][0]
    assert "обрезан" not in response["errors"][0]
    assert state.invalid_count == 1
