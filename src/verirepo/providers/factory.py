"""Construct the configured model backend."""

from __future__ import annotations

from typing import TYPE_CHECKING

from verirepo.errors import ConfigurationError
from verirepo.providers.gemini import GeminiBackend
from verirepo.providers.ollama import OllamaBackend

if TYPE_CHECKING:
    from verirepo.config import Settings
    from verirepo.providers.base import StructuredModelBackend


def create_model_backend(settings: Settings) -> StructuredModelBackend:
    """Create one provider adapter from validated settings."""

    if settings.model_provider == "ollama":
        return OllamaBackend(settings)
    if settings.model_provider == "gemini":
        return GeminiBackend(settings)
    msg = f"Unsupported model provider: {settings.model_provider}"
    raise ConfigurationError(msg)
