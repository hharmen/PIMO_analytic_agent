from types import SimpleNamespace

from app import config
from app.agent.service import _RunState, _call_llm


class FakeCompletions:
    def __init__(self):
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        reason = "length" if self.calls == 1 else "stop"
        usage = SimpleNamespace(prompt_tokens=4, completion_tokens=2) if self.calls == 1 else None
        return SimpleNamespace(
            choices=[SimpleNamespace(finish_reason=reason, message=SimpleNamespace(content="ok"))],
            usage=usage,
        )


def test_truncation_state_resets_after_a_complete_response(monkeypatch):
    monkeypatch.setattr(config, "LLM_USE_TOOLS", False)
    completions = FakeCompletions()
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    state = _RunState()

    _call_llm(client, [{"role": "user", "content": "requirements"}], False, state)
    assert state.truncated is True

    _call_llm(client, [{"role": "user", "content": "requirements"}], False, state)
    assert state.truncated is False
    assert state.usage == {"llm_calls": 2, "prompt_tokens": 4, "completion_tokens": 2}
