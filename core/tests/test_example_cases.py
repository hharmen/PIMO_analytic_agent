"""Сквозные тесты с реальными LLM и TLC.

Запуск из core: задать настройки LLM, запустить checker и выполнить
PIMO_RUN_LIVE_CASES=1 python -m pytest -q tests/test_example_cases.py.
Для версий с эндпоинтом /files также нужен запущенный File Service.
"""

import os
from pathlib import Path
from uuid import uuid4

import pytest

from app.agent.service import missing_llm_settings
from tests.conftest import register_and_login


CASES = Path(__file__).resolve().parents[2] / "example_cases"
HOLDS = "PROPERTY_HOLDS"
VIOLATED = "PROPERTY_VIOLATED"

pytestmark = pytest.mark.skipif(
    os.environ.get("PIMO_RUN_LIVE_CASES") != "1",
    reason="прогон с настоящей LLM включается через PIMO_RUN_LIVE_CASES=1",
)


def _assert_check(reply, expected):
    explanation = reply["assistant_message"]["content"]
    assert explanation.strip()
    run = reply["check_run"]
    assert run is not None, explanation
    result = run["result_json"]
    assert result["engine"] == "TLC"
    assert run["status"] == expected, (explanation, result)

    safety_results = [
        item for item in result["results"]
        if item["property_type"] in ("invariant", "forbidden_state")
        and item["status"] == expected
    ]
    assert safety_results, result
    if expected == VIOLATED:
        assert any(
            len(item.get("counterexample", {}).get("steps", [])) >= 2
            for item in safety_results
        ), result


@pytest.mark.parametrize(
    "name, first_status, additional_status",
    [
        pytest.param("simple_case", HOLDS, None, id="simple_case"),
        pytest.param("first_false", VIOLATED, HOLDS, id="first_false"),
        pytest.param("first_true", HOLDS, VIOLATED, id="first_true"),
    ],
)
def test_example_case(client, name, first_status, additional_status):
    missing = missing_llm_settings()
    assert not missing, f"Для прогона с LLM нужно задать: {', '.join(missing)}"

    headers = register_and_login(client, f"live-{uuid4().hex}@example.com")
    response = client.post("/chats", headers=headers)
    assert response.status_code == 201, response.text
    chat_path = f"/chats/{response.json()['id']}"
    messages_path = f"{chat_path}/messages"

    case_file = CASES / f"{name}.txt"
    first_content = case_file.read_text(encoding="utf-8").strip()
    first_message = {"content": first_content}
    attached = None
    if additional_status is not None and "/files" in client.app.openapi()["paths"]:
        response = client.post(
            "/files",
            headers=headers,
            files={"file": (case_file.name, case_file.read_bytes(), "text/plain")},
        )
        assert response.status_code == 201, response.text
        uploaded = response.json()
        assert uploaded["text"] == first_content
        first_message = {"content": uploaded["text"], "file_id": uploaded["id"]}
        attached = {"id": uploaded["id"], "filename": case_file.name}

    response = client.post(messages_path, headers=headers, json=first_message)
    assert response.status_code == 201, response.text
    first_reply = response.json()
    assert first_reply["user_message"].get("file") == attached

    expected_messages = [first_reply["user_message"], first_reply["assistant_message"]]
    checks = [(first_reply, first_status)]
    if additional_status is not None:
        clarification = (CASES / f"{name}_additional.txt").read_text(encoding="utf-8").strip()
        response = client.post(messages_path, headers=headers, json={"content": clarification})
        assert response.status_code == 201, response.text
        additional_reply = response.json()
        assert additional_reply["user_message"].get("file") is None
        expected_messages.extend([additional_reply["user_message"], additional_reply["assistant_message"]])
        checks.append((additional_reply, additional_status))

    for reply, expected in checks:
        _assert_check(reply, expected)

    response = client.get(messages_path, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json() == expected_messages

    response = client.get(f"{chat_path}/checks", headers=headers)
    assert response.status_code == 200, response.text
    expected_runs = [reply["check_run"]["id"] for reply, _ in checks]
    assert [run["id"] for run in response.json()] == expected_runs
