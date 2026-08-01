"""Backward-compatible Gemini agent-driver wrapper."""

from __future__ import annotations

from typing import TYPE_CHECKING

from verirepo.agent.backend import BackendAgentDriver
from verirepo.errors import ProviderError
from verirepo.providers.gemini import ClientFactory, GeminiBackend

if TYPE_CHECKING:
    from verirepo.agent.schemas import ModelAgentDecision
    from verirepo.config import Settings


class GeminiAgentDriver:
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
        self._driver = BackendAgentDriver(backend)

    def decide(self, prompt: str) -> ModelAgentDecision:
        try:
            return self._driver.decide(prompt)
        except ProviderError as exc:
            if "invalid structured output" in str(exc):
                msg = "Gemini returned an invalid agent decision."
                raise ProviderError(msg) from exc
            raise
