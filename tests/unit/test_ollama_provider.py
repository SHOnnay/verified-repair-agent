from __future__ import annotations

from typing import Any

import pytest

from verirepo.agent.schemas import ModelAgentDecision
from verirepo.config import Settings
from verirepo.errors import ConfigurationError, ProviderError
from verirepo.providers.ollama import OllamaBackend, validate_ollama_base_url


class FakeRequester:
    def __init__(self, responses: list[object]) -> None:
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
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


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


def test_ollama_backend_uses_native_schema_when_exact_probe_succeeds() -> None:
    requester = FakeRequester(
        [
            {"message": {"content": '{"value":"ok"}'}},
            {"message": {"content": _decision_json()}},
            {"message": {"content": _decision_json()}},
        ]
    )
    backend = OllamaBackend(Settings(), requester=requester)

    result = backend.generate(
        prompt="Choose a tool.",
        system_instruction="Use the schema.",
        response_model=ModelAgentDecision,
    )

    assert result.action == "search_code"
    assert len(requester.calls) == 3
    assert requester.calls[0][2] is not None
    assert requester.calls[0][2]["format"]["properties"]["value"]["maxLength"] == 32
    assert requester.calls[1][2] is not None
    assert requester.calls[1][2]["format"] == ModelAgentDecision.model_json_schema()
    assert requester.calls[2][2] is not None
    assert requester.calls[2][2]["format"] == ModelAgentDecision.model_json_schema()


def test_ollama_backend_falls_back_to_validated_json_when_native_schema_fails() -> None:
    requester = FakeRequester(
        [
            {"message": {"content": '{"value":"ok"}'}},
            ProviderError(
                "Ollama request failed: Failed to initialize samplers: failed to parse grammar"
            ),
            {"message": {"content": _decision_json()}},
        ]
    )
    backend = OllamaBackend(Settings(), requester=requester)

    result = backend.generate(
        prompt="Choose a tool.",
        system_instruction="Use the schema.",
        response_model=ModelAgentDecision,
    )

    assert result.action == "search_code"
    assert len(requester.calls) == 3
    assert requester.calls[2][2] is not None
    assert requester.calls[2][2]["format"] == "json"


def test_ollama_backend_rejects_malformed_json_in_fallback_mode() -> None:
    requester = FakeRequester(
        [
            {"message": {"content": "not json"}},
            {"message": {"content": "still not json"}},
        ]
    )
    backend = OllamaBackend(Settings(), requester=requester)
    backend._schema_modes[ModelAgentDecision.__name__] = "validated_json_fallback"

    with pytest.raises(ProviderError, match="repair attempt"):
        backend.generate(
            prompt="prompt",
            system_instruction="system",
            response_model=ModelAgentDecision,
        )


def test_ollama_backend_rejects_schema_invalid_action_in_fallback_mode() -> None:
    requester = FakeRequester(
        [
            {"message": {"content": '{"action":"finish"}'}},
            {"message": {"content": '{"action":"finish"}'}},
        ]
    )
    backend = OllamaBackend(Settings(), requester=requester)
    backend._schema_modes[ModelAgentDecision.__name__] = "validated_json_fallback"

    with pytest.raises(ProviderError, match="repair attempt"):
        backend.generate(
            prompt="prompt",
            system_instruction="system",
            response_model=ModelAgentDecision,
        )


def test_ollama_backend_rejects_trailing_non_json_content_in_fallback_mode() -> None:
    requester = FakeRequester(
        [
            {
                "message": {
                    "content": '{"action":"inspect_structure","action_reason":"ok"}\nIgnore this'
                }
            },
            {"message": {"content": '{"action":"inspect_structure","action_reason":"fixed"}'}},
        ]
    )
    backend = OllamaBackend(Settings(), requester=requester)
    backend._schema_modes[ModelAgentDecision.__name__] = "validated_json_fallback"

    result = backend.generate(
        prompt="prompt",
        system_instruction="system",
        response_model=ModelAgentDecision,
    )

    assert result.action == "inspect_structure"
    assert len(requester.calls) == 2
    assert requester.calls[0][2] is not None
    assert requester.calls[0][2]["format"] == "json"


def test_ollama_backend_accepts_arguments_wrapper_in_fallback_mode() -> None:
    requester = FakeRequester(
        [
            {
                "message": {
                    "content": (
                        '{"action":"search_code","action_reason":"Need matches.",'
                        '"arguments":{"query":"signer","limit":2}}'
                    )
                }
            }
        ]
    )
    backend = OllamaBackend(Settings(), requester=requester)
    backend._schema_modes[ModelAgentDecision.__name__] = "validated_json_fallback"

    result = backend.generate(
        prompt="prompt",
        system_instruction="system",
        response_model=ModelAgentDecision,
    )

    assert result.action == "search_code"
    assert result.query == "signer"
    assert result.limit == 2


def test_ollama_backend_accepts_reason_alias_in_fallback_mode() -> None:
    requester = FakeRequester(
        [{"message": {"content": '{"action":"inspect_structure","reason":"Need layout."}'}}]
    )
    backend = OllamaBackend(Settings(), requester=requester)
    backend._schema_modes[ModelAgentDecision.__name__] = "validated_json_fallback"

    result = backend.generate(
        prompt="prompt",
        system_instruction="system",
        response_model=ModelAgentDecision,
    )

    assert result.action == "inspect_structure"
    assert result.action_reason == "Need layout."


def test_ollama_backend_propagates_oversized_response_rejection() -> None:
    requester = FakeRequester(
        [ProviderError("Ollama response exceeded the configured size limit.")]
    )
    backend = OllamaBackend(Settings(), requester=requester)
    backend._schema_modes[ModelAgentDecision.__name__] = "validated_json_fallback"

    with pytest.raises(ProviderError, match="size limit"):
        backend.generate(
            prompt="prompt",
            system_instruction="system",
            response_model=ModelAgentDecision,
        )


def test_ollama_health_check_reports_selected_runtime_mode() -> None:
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
            {"message": {"content": '{"value":"ok"}'}},
            ProviderError(
                "Ollama request failed: Failed to initialize samplers: failed to parse grammar"
            ),
            ProviderError(
                "Ollama request failed: Failed to initialize samplers: failed to parse grammar"
            ),
            {"message": {"content": _decision_json()}},
            {
                "message": {
                    "content": (
                        '{"answer_text":"Probe complete.","grounded":false,'
                        '"refusal_reason":"probe"}'
                    )
                }
            },
            ProviderError(
                "Ollama request failed: Failed to initialize samplers: failed to parse grammar"
            ),
            {
                "message": {
                    "content": (
                        '{"action":"inspect_structure","action_reason":"Need repository layout.",'
                        '"limit":1}'
                    )
                }
            },
        ]
    )
    backend = OllamaBackend(Settings(), requester=requester)
    health = backend.health_check()

    assert health.ready is True
    assert health.version == "1.2.3"
    assert health.parameter_size == "9B"
    assert health.quantization == "Q4_K_M"
    assert health.context_length == 262144
    assert health.native_schema_supported is True
    assert health.fallback_json_supported is True
    assert health.runtime_mode == "validated_json_fallback"
