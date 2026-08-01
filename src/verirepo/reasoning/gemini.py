"""Backward-compatible Gemini reasoner wrapper."""

from __future__ import annotations

from typing import TYPE_CHECKING

from verirepo.providers.gemini import ClientFactory, GeminiBackend
from verirepo.reasoning.backend import BackendReasoner

if TYPE_CHECKING:
    from verirepo.config import Settings
    from verirepo.reasoning.schemas import ModelGroundedResponse


class GeminiReasoner:
    """Gemini-specific wrapper retained for API compatibility and direct tests."""

    def __init__(
        self,
        settings: Settings,
        *,
        client_factory: ClientFactory | None = None,
    ) -> None:
        backend = (
            GeminiBackend(settings)
            if client_factory is None
            else GeminiBackend(settings, client_factory=client_factory)
        )
        self._reasoner = BackendReasoner(backend)

    def generate(self, prompt: str) -> ModelGroundedResponse:
        return self._reasoner.generate(prompt)
