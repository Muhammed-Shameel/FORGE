from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.config import Settings
from app.services.gemini_service import (
    GeminiConfigurationError,
    GeminiService,
    GeminiTimeoutError,
)


def _make_settings(api_key: str = "test-key") -> Settings:
    return Settings(
        _env_file=None,
        gemini_api_key=api_key,
        gemini_model="gemini-test-model",
        gemini_timeout_seconds=15,
    )


def test_missing_api_key_raises_configuration_error() -> None:
    service = GeminiService(_make_settings(api_key=""))
    with pytest.raises(GeminiConfigurationError):
        service.generate_mentor_response("system", [{"role": "user", "parts": [{"text": "hi"}]}])


def test_valid_structured_json_and_token_extraction(monkeypatch: pytest.MonkeyPatch) -> None:
    service = GeminiService(_make_settings())

    fake_response = SimpleNamespace(
        text='{"reply": "Inspect train.py first.", "teaching_level": "LEVEL 1 — Investigation", "hint_level": 1, "next_focus": "Read the training loop"}',
        usage_metadata=SimpleNamespace(
            prompt_token_count=120,
            candidates_token_count=45,
            total_token_count=165,
        ),
    )

    class FakeModels:
        def generate_content(self, **_kwargs):
            return fake_response

    monkeypatch.setattr(service, "_get_client", lambda: SimpleNamespace(models=FakeModels()))

    result = service.generate_mentor_response("system", [{"role": "user", "parts": [{"text": "help"}]}])
    assert result.structured.reply == "Inspect train.py first."
    assert result.structured.hint_level == 1
    assert result.prompt_tokens == 120
    assert result.completion_tokens == 45
    assert result.total_tokens == 165


def test_malformed_json_falls_back_gracefully(monkeypatch: pytest.MonkeyPatch) -> None:
    service = GeminiService(_make_settings())

    fake_response = SimpleNamespace(
        text="Not valid JSON, just plain mentor advice.",
        usage_metadata=SimpleNamespace(
            prompt_token_count=50,
            candidates_token_count=20,
            total_token_count=70,
        ),
    )

    class FakeModels:
        def generate_content(self, **_kwargs):
            return fake_response

    monkeypatch.setattr(service, "_get_client", lambda: SimpleNamespace(models=FakeModels()))

    result = service.generate_mentor_response("system", [{"role": "user", "parts": [{"text": "help"}]}])
    assert result.structured.reply == "Not valid JSON, just plain mentor advice."
    assert result.structured.hint_level == 0


def test_timeout_error_is_mapped(monkeypatch: pytest.MonkeyPatch) -> None:
    service = GeminiService(_make_settings())

    class FakeModels:
        def generate_content(self, **_kwargs):
            raise TimeoutError("request timed out")

    monkeypatch.setattr(service, "_get_client", lambda: SimpleNamespace(models=FakeModels()))

    with pytest.raises(GeminiTimeoutError):
        service.generate_mentor_response("system", [{"role": "user", "parts": [{"text": "help"}]}])
