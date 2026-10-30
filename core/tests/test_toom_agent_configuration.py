import pytest

from app import config
from app.agent import service


def test_missing_custom_certificate_file_is_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "LLM_CA_FILE", str(tmp_path / "missing.pem"))

    with pytest.raises(RuntimeError, match="LLM_CA_FILE"):
        service.llm_ssl_context()


def test_missing_llm_settings_lists_each_required_value(monkeypatch):
    monkeypatch.setattr(config, "LLM_BASE_URL", "")
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    monkeypatch.setattr(config, "LLM_MODEL", "test-model")

    assert service.missing_llm_settings() == ["LLM_BASE_URL", "LLM_API_KEY"]
