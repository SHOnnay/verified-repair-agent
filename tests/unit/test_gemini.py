from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from verirepo.config import Settings
from verirepo.errors import ConfigurationError, ProviderError
from verirepo.reasoning.gemini import GeminiReasoner
from verirepo.reasoning.schemas import ModelCitation, ModelGroundedResponse


class FakeGenerateContentConfig:
    def __init__(self, **kwargs: Any) -> None:
        self.values = kwargs


class FakeTypes:
    GenerateContentConfig = FakeGenerateContentConfig


@dataclass
class FakeResponse:
    parsed: object | None = None
    text: str | None = None


class FakeModels:
    def __init__(self, response: FakeResponse | BaseException) -> None:
        self.response = response
        self.calls: list[dict[str, object]] = []

    def generate_content(self, **kwargs: object) -> FakeResponse:
        self.calls.append(kwargs)
        if isinstance(self.response, BaseException):
            raise self.response
        return self.response


class FakeClient:
    def __init__(self, response: FakeResponse | BaseException) -> None:
        self.models = FakeModels(response)
        self.closed = False

    def close(self) -> None:
        self.closed = True


def _valid_response() -> ModelGroundedResponse:
    return ModelGroundedResponse(
        answer_text="Supported.",
        grounded=True,
        citations=(ModelCitation(file_path="app.py", line_start=1, line_end=1),),
    )


def test_gemini_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ConfigurationError, match="GEMINI_API_KEY"):
        GeminiReasoner(Settings())


def test_gemini_accepts_parsed_pydantic_response(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "secret")
    client = FakeClient(FakeResponse(parsed=_valid_response()))
    reasoner = GeminiReasoner(
        Settings(),
        client_factory=lambda _key, _settings: (client, FakeTypes),
    )
    result = reasoner.generate("prompt")
    assert result.grounded
    assert client.closed
    config = client.models.calls[0]["config"]
    assert isinstance(config, FakeGenerateContentConfig)
    assert config.values["response_mime_type"] == "application/json"


def test_gemini_validates_mapping_and_json_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "secret")
    mapping = _valid_response().model_dump()
    first_client = FakeClient(FakeResponse(parsed=mapping))
    first = GeminiReasoner(
        Settings(),
        client_factory=lambda _key, _settings: (first_client, FakeTypes),
    )
    assert first.generate("prompt").answer_text == "Supported."

    second_client = FakeClient(FakeResponse(text=_valid_response().model_dump_json()))
    second = GeminiReasoner(
        Settings(),
        client_factory=lambda _key, _settings: (second_client, FakeTypes),
    )
    assert second.generate("prompt").grounded


def test_gemini_rejects_empty_or_invalid_structured_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "secret")
    empty_client = FakeClient(FakeResponse())
    reasoner = GeminiReasoner(
        Settings(),
        client_factory=lambda _key, _settings: (empty_client, FakeTypes),
    )
    with pytest.raises(ProviderError, match="no structured"):
        reasoner.generate("prompt")

    invalid_client = FakeClient(FakeResponse(text='{"answer_text": "x"}'))
    invalid = GeminiReasoner(
        Settings(),
        client_factory=lambda _key, _settings: (invalid_client, FakeTypes),
    )
    with pytest.raises(ProviderError, match="invalid structured"):
        invalid.generate("prompt")


def test_gemini_redacts_key_from_provider_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "top-secret")
    client = FakeClient(RuntimeError("request failed for top-secret\nsecond line"))
    reasoner = GeminiReasoner(
        Settings(),
        client_factory=lambda _key, _settings: (client, FakeTypes),
    )
    with pytest.raises(ProviderError) as exc_info:
        reasoner.generate("prompt")
    assert "top-secret" not in str(exc_info.value)
    assert "<redacted>" in str(exc_info.value)
    assert client.closed
