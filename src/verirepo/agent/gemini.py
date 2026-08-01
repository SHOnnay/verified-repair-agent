"""Backward-compatible Gemini agent-driver wrapper."""

from __future__ import annotations

from verirepo.agent.backend import BackendAgentDriver
from verirepo.agent.schemas import ModelAgentDecision
from verirepo.config import Settings
from verirepo.errors import ProviderError
from verirepo.providers.gemini import ClientFactory, GeminiBackend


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
                raise ProviderError("Gemini returned an invalid agent decision.") from exc
            raise
