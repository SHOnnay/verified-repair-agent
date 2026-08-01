"""Provider-neutral agent decision adapter."""

from __future__ import annotations

from typing import TYPE_CHECKING

from verirepo.agent.prompts import AGENT_SYSTEM_INSTRUCTION
from verirepo.agent.schemas import ModelAgentDecision

if TYPE_CHECKING:
    from verirepo.providers.base import StructuredModelBackend


class BackendAgentDriver:
    """Ask any configured backend for one schema-validated agent action."""

    def __init__(self, backend: StructuredModelBackend) -> None:
        self._backend = backend

    def decide(self, prompt: str) -> ModelAgentDecision:
        return self._backend.generate(
            prompt=prompt,
            system_instruction=AGENT_SYSTEM_INSTRUCTION,
            response_model=ModelAgentDecision,
        )
