from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from verirepo.agent.schemas import ModelAgentDecision
from verirepo.config import Settings
from verirepo.errors import ConfigurationError, ProviderError
from verirepo.providers.ollama import OllamaBackend, validate_ollama_base_url


class FakeRequester:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, str, dict[str, Any] | None, float, int]] = []

    def __call__(
        self,
        method: str,
        url: str,
        payload: dict[str, Any] | None,
        timeout: float,
        max_bytes: int,
    ) -> dict[str, Any]:
        self.calls.append((method, url, payload, timeout, max_bytes))
        return self.responses.pop(0)


def _decision_json() -> str:
    return ModelAgentDecision(
        action="search_code",
        action_reason="Find the relevant implementation.",
        query="payment retry",
        limit=4,
    ).model_dump_json()


@pytest.mark.parametrize(
    "url",
    [
        "ftp://localhost:11434",
        "http://user:pass@localhost:11434",
        "http://localhost:11434/api",
        "http://localhost:11434?x=1",
        "http://localhost:bad",
    ],
)
def test_validate_ollama_base_url_rejects_unsafe_values(url: str) -> None:
    with pytest.raises(ConfigurationError):
        validate_ollama_base_url(url, allow_remote=False)


def test_validate_ollama_base_url_is_local_by_default() -> None:
    assert (
        validate_ollama_base_url("http://127.0.0.1:11434/", allow_remote=False)
        == "http://127.0.0.1:11434"
    )
    with pytest.raises(ConfigurationError, match="Remote Ollama"):
        validate_ollama_base_url("https://models.example.com", allow_remote=False)
    assert (
        validate_ollama_base_url("https://models.example.com", allow_remote=True)
        == "https://models.example.com"
    )


def test_ollama_backend_generates_schema_constrained_response() -> None:
    requester = FakeRequester([{"message": {"content": _decision_json()}}])
    backend = OllamaBackend(Settings(), requester=requester)

    result = backend.generate(
        prompt="Choose a tool.",
        system_instruction="Use the schema.",
        response_model=ModelAgentDecision,
    )

    assert result.action == "search_code"
    method, url, payload, timeout, max_bytes = requester.calls[0]
    assert method == "POST"
    assert url == "http://127.0.0.1:11434/api/chat"
    assert payload is not None
    assert payload["model"] == "qwen3.5:9b"
    assert payload["stream"] is False
    assert payload["think"] is False
    assert payload["format"] == ModelAgentDecision.model_json_schema()
    assert timeout == 60
    assert max_bytes == 2 * 1024 * 1024


def test_ollama_backend_rejects_invalid_structured_content() -> None:
    requester = FakeRequester([{"message": {"content": '{"action":"finish"}'}}])
    backend = OllamaBackend(Settings(), requester=requester)
    with pytest.raises(ProviderError, match="invalid structured output"):
        backend.generate(
            prompt="prompt",
            system_instruction="system",
            response_model=ModelAgentDecision,
        )


def test_ollama_health_check_reports_model_metadata() -> None:
    requester = FakeRequester(
        [
            {"version": "1.2.3"},
            {
                "details": {
                    "parameter_size": "9B",
                    "quantization_level": "Q4_K_M",
                },
                "model_info": {"qwen.context_length": 262144},
            },
        ]
    )
    backend = OllamaBackend(Settings(), requester=requester)
    health = backend.health_check()
    assert health.ready
    assert health.version == "1.2.3"
    assert health.parameter_size == "9B"
    assert health.quantization == "Q4_K_M"
    assert health.context_length == 262144
    assert [call[1] for call in requester.calls] == [
        "http://127.0.0.1:11434/api/version",
        "http://127.0.0.1:11434/api/show",
    ]
