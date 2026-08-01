from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from verirepo.agent.gemini import GeminiAgentDriver
from verirepo.agent.schemas import ModelAgentDecision
from verirepo.config import Settings
from verirepo.errors import ConfigurationError, ProviderError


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


def _decision() -> ModelAgentDecision:
    return ModelAgentDecision(
        action="search_code",
        action_reason="Find authentication code.",
        query="authentication token",
        limit=3,
    )


def test_agent_driver_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ConfigurationError, match="GEMINI_API_KEY"):
        GeminiAgentDriver(Settings())


def test_agent_driver_accepts_parsed_and_json_responses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "secret")
    parsed_client = FakeClient(FakeResponse(parsed=_decision()))
    parsed_driver = GeminiAgentDriver(
        Settings(),
        client_factory=lambda _key, _settings: (parsed_client, FakeTypes),
    )
    assert parsed_driver.decide("prompt").action == "search_code"
    assert parsed_client.closed
    config = parsed_client.models.calls[0]["config"]
    assert isinstance(config, FakeGenerateContentConfig)
    assert config.values["response_schema"] is ModelAgentDecision

    text_client = FakeClient(FakeResponse(text=_decision().model_dump_json()))
    text_driver = GeminiAgentDriver(
        Settings(),
        client_factory=lambda _key, _settings: (text_client, FakeTypes),
    )
    assert text_driver.decide("prompt").query == "authentication token"


def test_agent_driver_rejects_invalid_response_and_redacts_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "top-secret")
    invalid_client = FakeClient(FakeResponse(text='{"action": "search_code"}'))
    invalid_driver = GeminiAgentDriver(
        Settings(),
        client_factory=lambda _key, _settings: (invalid_client, FakeTypes),
    )
    with pytest.raises(ProviderError, match="invalid agent decision"):
        invalid_driver.decide("prompt")

    failing_client = FakeClient(RuntimeError("request failed for top-secret"))
    failing_driver = GeminiAgentDriver(
        Settings(),
        client_factory=lambda _key, _settings: (failing_client, FakeTypes),
    )
    with pytest.raises(ProviderError) as exc_info:
        failing_driver.decide("prompt")
    assert "top-secret" not in str(exc_info.value)
    assert "<redacted>" in str(exc_info.value)
    assert failing_client.closed
