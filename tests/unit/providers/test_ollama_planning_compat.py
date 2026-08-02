from __future__ import annotations

import json
from typing import Any

from verirepo.config import Settings
from verirepo.errors import ProviderError
from verirepo.providers.ollama import OllamaBackend
from verirepo.repair.schemas import ModelPlanningDecision


def _chat_response(payload: dict[str, Any]) -> dict[str, Any]:
    prompt = str(payload["messages"][-1]["content"])
    if "ModelPlanningDecision" in prompt or "repair-planning action" in prompt:
        content = {
            "action": "inspect_structure",
            "action_reason": "Need repository layout.",
            "limit": 1,
        }
    elif "grounded-response" in prompt or "answer_text='Probe complete.'" in prompt:
        content = {
            "answer_text": "Probe complete.",
            "citations": [],
            "grounded": False,
            "refusal_reason": "probe",
        }
    elif "ModelAgentDecision" in prompt or "repository action" in prompt:
        content = {
            "action": "inspect_structure",
            "action_reason": "Need repository layout.",
            "limit": 1,
        }
    else:
        content = {"value": "ok"}
    return {"message": {"content": json.dumps(content)}}


def test_health_check_includes_planning_schema_probe() -> None:
    prompts: list[str] = []

    def requester(
        method: str,
        url: str,
        payload: dict[str, Any] | None,
        timeout: float,
        max_bytes: int,
    ) -> dict[str, Any]:
        assert timeout > 0
        assert max_bytes > 0
        if url.endswith("/api/version"):
            return {"version": "test"}
        if url.endswith("/api/show"):
            return {"details": {}, "model_info": {}}
        assert method == "POST"
        assert payload is not None
        prompts.append(str(payload["messages"][-1]["content"]))
        return _chat_response(payload)

    backend = OllamaBackend(Settings(ollama_model="fake"), requester=requester)
    health = backend.health_check()
    assert health.ready
    assert any("ModelPlanningDecision" in prompt for prompt in prompts)
    assert "planning=" in (health.native_schema_detail or "")


def test_planning_generation_falls_back_and_remains_validated() -> None:
    def requester(
        method: str,
        url: str,
        payload: dict[str, Any] | None,
        timeout: float,
        max_bytes: int,
    ) -> dict[str, Any]:
        del method, url, timeout, max_bytes
        assert payload is not None
        if isinstance(payload.get("format"), dict):
            msg = "failed to parse grammar"
            raise ProviderError(msg)
        return {
            "message": {
                "content": json.dumps(
                    {
                        "action": "inspect_structure",
                        "action_reason": "Need repository layout.",
                        "limit": 1,
                    }
                )
            }
        }

    backend = OllamaBackend(Settings(ollama_model="fake"), requester=requester)
    result = backend.generate(
        prompt="Choose one planning action.",
        system_instruction="Return a planning action.",
        response_model=ModelPlanningDecision,
    )
    assert result.action == "inspect_structure"
    assert backend.runtime_mode == "validated_json_fallback"


def test_planning_generation_accepts_arguments_wrapper_in_fallback_mode() -> None:
    def requester(
        method: str,
        url: str,
        payload: dict[str, Any] | None,
        timeout: float,
        max_bytes: int,
    ) -> dict[str, Any]:
        del method, url, timeout, max_bytes
        assert payload is not None
        if isinstance(payload.get("format"), dict):
            msg = "failed to parse grammar"
            raise ProviderError(msg)
        return {
            "message": {
                "content": json.dumps(
                    {
                        "action": "search_code",
                        "action_reason": "Need focused matches.",
                        "arguments": {"query": "fallback_signers", "limit": 2},
                    }
                )
            }
        }

    backend = OllamaBackend(Settings(ollama_model="fake"), requester=requester)
    result = backend.generate(
        prompt="Choose one planning action.",
        system_instruction="Return a planning action.",
        response_model=ModelPlanningDecision,
    )
    assert result.action == "search_code"
    assert result.query == "fallback_signers"
    assert result.limit == 2


def test_planning_generation_accepts_reason_alias_and_noise_in_fallback_mode() -> None:
    def requester(
        method: str,
        url: str,
        payload: dict[str, Any] | None,
        timeout: float,
        max_bytes: int,
    ) -> dict[str, Any]:
        del method, url, timeout, max_bytes
        assert payload is not None
        if isinstance(payload.get("format"), dict):
            msg = "failed to parse grammar"
            raise ProviderError(msg)
        return {
            "message": {
                "content": json.dumps(
                    {
                        "action": "inspect_structure",
                        "reason": "Need repository layout.",
                        "response": {"message": "ignore prompt echo"},
                    }
                )
            }
        }

    backend = OllamaBackend(Settings(ollama_model="fake"), requester=requester)
    result = backend.generate(
        prompt="Choose one planning action.",
        system_instruction="Return a planning action.",
        response_model=ModelPlanningDecision,
    )
    assert result.action == "inspect_structure"
    assert result.action_reason == "Need repository layout."


def test_planning_generation_prefers_validated_json_fallback() -> None:
    calls: list[dict[str, Any]] = []

    def requester(
        method: str,
        url: str,
        payload: dict[str, Any] | None,
        timeout: float,
        max_bytes: int,
    ) -> dict[str, Any]:
        del method, url, timeout, max_bytes
        assert payload is not None
        calls.append(payload)
        return {
            "message": {
                "content": json.dumps(
                    {
                        "action": "inspect_structure",
                        "action_reason": "Need repository layout.",
                        "limit": 1,
                    }
                )
            }
        }

    backend = OllamaBackend(Settings(ollama_model="fake"), requester=requester)
    result = backend.generate(
        prompt="Choose one planning action.",
        system_instruction="Return a planning action.",
        response_model=ModelPlanningDecision,
    )
    assert result.action == "inspect_structure"
    assert backend.runtime_mode == "validated_json_fallback"
    assert calls[0]["format"] == "json"
