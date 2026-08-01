"""Provider-neutral reasoning adapter."""

from __future__ import annotations

from verirepo.providers.base import StructuredModelBackend
from verirepo.reasoning.prompts import SYSTEM_INSTRUCTION
from verirepo.reasoning.schemas import ModelGroundedResponse


class BackendReasoner:
    """Generate grounded-response schemas through any configured backend."""

    def __init__(self, backend: StructuredModelBackend) -> None:
        self._backend = backend

    def generate(self, prompt: str) -> ModelGroundedResponse:
        return self._backend.generate(
            prompt=prompt,
            system_instruction=SYSTEM_INSTRUCTION,
            response_model=ModelGroundedResponse,
        )
