from __future__ import annotations

import pytest

from verirepo.config import Settings
from verirepo.errors import ConfigurationError
from verirepo.providers.factory import create_model_backend
from verirepo.providers.ollama import OllamaBackend


def test_factory_defaults_to_ollama() -> None:
    backend = create_model_backend(Settings())
    assert isinstance(backend, OllamaBackend)
    assert backend.model_name == "qwen3.5:9b"


def test_factory_rejects_unknown_provider() -> None:
    with pytest.raises(ConfigurationError, match="Unsupported"):
        create_model_backend(Settings(model_provider="unknown"))
