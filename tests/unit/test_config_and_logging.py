from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import pytest

from verirepo.config import Settings
from verirepo.errors import ConfigurationError
from verirepo.logging_setup import SecretRedactionFilter, configure_logging

if TYPE_CHECKING:
    from pathlib import Path


def test_settings_read_valid_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("VERIREPO_CLONE_TIMEOUT_SECONDS", "7")
    monkeypatch.setenv("VERIREPO_MAX_FILE_COUNT", "12")
    monkeypatch.setenv("VERIREPO_TEMP_DIR", str(tmp_path))
    settings = Settings.from_env()
    assert settings.clone_timeout_seconds == 7
    assert settings.max_file_count == 12
    assert settings.temporary_parent == tmp_path


@pytest.mark.parametrize("value", ["abc", "0", "-1"])
def test_settings_reject_invalid_positive_integer(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    monkeypatch.setenv("VERIREPO_MAX_FILE_COUNT", value)
    with pytest.raises(ConfigurationError):
        Settings.from_env()


def test_settings_reject_missing_temp_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("VERIREPO_TEMP_DIR", str(tmp_path / "missing"))
    with pytest.raises(ConfigurationError):
        Settings.from_env()


def test_secret_redaction_filter_replaces_values() -> None:
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="api_key=secret token:abc Authorization: Bearer xyz normal=value",
        args=(),
        exc_info=None,
    )
    assert SecretRedactionFilter().filter(record) is True
    assert "secret" not in record.getMessage()
    assert "abc" not in record.getMessage()
    assert "xyz" not in record.getMessage()
    assert "normal=value" in record.getMessage()


def test_configure_logging_sets_root_level() -> None:
    configure_logging(verbose=True)
    assert logging.getLogger().level == logging.DEBUG


def test_settings_default_to_local_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "VERIREPO_MODEL_PROVIDER",
        "VERIREPO_PROVIDER",
        "VERIREPO_MODEL",
        "VERIREPO_OLLAMA_MODEL",
    ):
        monkeypatch.delenv(name, raising=False)
    settings = Settings.from_env()
    assert settings.model_provider == "ollama"
    assert settings.selected_model == "qwen3.5:9b"
    assert settings.allow_remote_ollama is False


def test_settings_select_provider_and_generic_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("VERIREPO_MODEL_PROVIDER", "gemini")
    monkeypatch.setenv("VERIREPO_MODEL", "gemini-test-model")
    settings = Settings.from_env()
    assert settings.model_provider == "gemini"
    assert settings.gemini_model == "gemini-test-model"
    assert settings.selected_model == "gemini-test-model"


def test_settings_reject_provider_and_boolean(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VERIREPO_MODEL_PROVIDER", "unknown")
    with pytest.raises(ConfigurationError, match="MODEL_PROVIDER"):
        Settings.from_env()
    monkeypatch.setenv("VERIREPO_MODEL_PROVIDER", "ollama")
    monkeypatch.setenv("VERIREPO_ALLOW_REMOTE_OLLAMA", "sometimes")
    with pytest.raises(ConfigurationError, match="ALLOW_REMOTE"):
        Settings.from_env()
