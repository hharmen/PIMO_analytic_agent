import json
from types import SimpleNamespace

from app.agent.service import _RunState, _handle_tool_call, compact_result


def test_unknown_tool_does_not_start_a_check():
    call = SimpleNamespace(function=SimpleNamespace(name="unexpected_tool", arguments="{}"))
    state = _RunState()

    response = json.loads(_handle_tool_call(call, state))

    assert response == {"error": "Неизвестный инструмент unexpected_tool"}
    assert state.model is None
    assert state.check_result is None
    assert state.invalid_count == 0


def test_checker_summary_discards_engine_output_and_limits_errors():
    result = {
        "status": "MODEL_INVALID",
        "engine_output": "raw output must stay internal",
        "errors": [{"path": f"variables[{index}]", "message": "invalid"} for index in range(25)],
    }

    summary = compact_result(result)

    assert summary["status"] == "MODEL_INVALID"
    assert len(summary["errors"]) == 15
    assert summary["errors"][0] == "variables[0]: invalid"
    assert summary["errors"][-1] == "variables[14]: invalid"
    assert "engine_output" not in summary
