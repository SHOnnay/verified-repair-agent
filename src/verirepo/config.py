"""Small, explicit configuration model for VeriRepo and its model backends."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from verirepo.errors import ConfigurationError

_MIB = 1024 * 1024
_ALLOWED_PROVIDERS = {"ollama", "gemini"}


def _positive_int_from_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        msg = f"{name} must be an integer, got {raw!r}."
        raise ConfigurationError(msg) from exc
    if value <= 0:
        msg = f"{name} must be greater than zero."
        raise ConfigurationError(msg)
    return value


def _bounded_positive_int_from_env(
    name: str,
    default: int,
    *,
    maximum: int,
) -> int:
    value = _positive_int_from_env(name, default)
    if value > maximum:
        msg = f"{name} must not exceed {maximum:,}."
        raise ConfigurationError(msg)
    return value


def _bool_from_env(name: str, *, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    msg = f"{name} must be one of true/false, 1/0, yes/no, or on/off."
    raise ConfigurationError(msg)


def _nonempty_env(name: str, default: str) -> str:
    value = os.getenv(name, default).strip()
    if not value:
        msg = f"{name} must not be empty."
        raise ConfigurationError(msg)
    return value


@dataclass(frozen=True, slots=True)
class Settings:
    """Validated runtime limits and provider configuration."""

    clone_timeout_seconds: int = 60
    git_command_timeout_seconds: int = 15
    max_repository_bytes: int = 200 * _MIB
    max_file_bytes: int = 512 * 1024
    max_file_count: int = 10_000
    max_process_output_bytes: int = 512 * 1024
    max_warning_count: int = 500
    max_index_bytes: int = 16 * _MIB
    provider_timeout_ms: int = 60_000
    provider_max_output_tokens: int = 2_048
    provider_max_response_bytes: int = 2 * _MIB
    agent_max_steps: int = 6
    agent_max_context_chars: int = 60_000
    agent_max_tool_result_chars: int = 16_000
    agent_max_read_lines: int = 80
    planning_max_steps: int = 10
    planning_max_evidence: int = 8
    planning_max_issue_chars: int = 12_000
    model_provider: str = "ollama"
    ollama_model: str = "qwen3.5:9b"
    ollama_base_url: str = "http://127.0.0.1:11434"
    allow_remote_ollama: bool = False
    gemini_model: str = "gemini-3.6-flash"
    temporary_parent: Path | None = None

    @property
    def selected_model(self) -> str:
        """Return the model selected by the active provider."""

        return self.ollama_model if self.model_provider == "ollama" else self.gemini_model

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings from a deliberately small environment surface."""

        temp_parent_raw = os.getenv("VERIREPO_TEMP_DIR")
        temp_parent = Path(temp_parent_raw).expanduser() if temp_parent_raw else None
        if temp_parent is not None and not temp_parent.is_dir():
            msg = f"VERIREPO_TEMP_DIR is not an existing directory: {temp_parent}"
            raise ConfigurationError(msg)

        provider = (
            os.getenv(
                "VERIREPO_MODEL_PROVIDER",
                os.getenv("VERIREPO_PROVIDER", "ollama"),
            )
            .strip()
            .lower()
        )
        if provider not in _ALLOWED_PROVIDERS:
            allowed = ", ".join(sorted(_ALLOWED_PROVIDERS))
            msg_0 = f"VERIREPO_MODEL_PROVIDER must be one of: {allowed}."
            raise ConfigurationError(msg_0)

        selected_override = os.getenv("VERIREPO_MODEL")
        ollama_model = _nonempty_env("VERIREPO_OLLAMA_MODEL", "qwen3.5:9b")
        gemini_model = _nonempty_env("VERIREPO_GEMINI_MODEL", "gemini-3.6-flash")
        if selected_override is not None:
            normalized_model = selected_override.strip()
            if not normalized_model:
                msg_0 = "VERIREPO_MODEL must not be empty."
                raise ConfigurationError(msg_0)
            if provider == "ollama":
                ollama_model = normalized_model
            else:
                gemini_model = normalized_model

        return cls(
            clone_timeout_seconds=_positive_int_from_env("VERIREPO_CLONE_TIMEOUT_SECONDS", 60),
            git_command_timeout_seconds=_positive_int_from_env("VERIREPO_GIT_TIMEOUT_SECONDS", 15),
            max_repository_bytes=_positive_int_from_env(
                "VERIREPO_MAX_REPOSITORY_BYTES", 200 * _MIB
            ),
            max_file_bytes=_positive_int_from_env("VERIREPO_MAX_FILE_BYTES", 512 * 1024),
            max_file_count=_positive_int_from_env("VERIREPO_MAX_FILE_COUNT", 10_000),
            max_process_output_bytes=_positive_int_from_env(
                "VERIREPO_MAX_PROCESS_OUTPUT_BYTES", 512 * 1024
            ),
            max_warning_count=_positive_int_from_env("VERIREPO_MAX_WARNING_COUNT", 500),
            max_index_bytes=_positive_int_from_env("VERIREPO_MAX_INDEX_BYTES", 16 * _MIB),
            provider_timeout_ms=_positive_int_from_env("VERIREPO_PROVIDER_TIMEOUT_MS", 60_000),
            provider_max_output_tokens=_positive_int_from_env(
                "VERIREPO_PROVIDER_MAX_OUTPUT_TOKENS", 2_048
            ),
            provider_max_response_bytes=_positive_int_from_env(
                "VERIREPO_PROVIDER_MAX_RESPONSE_BYTES", 2 * _MIB
            ),
            agent_max_steps=_positive_int_from_env("VERIREPO_AGENT_MAX_STEPS", 6),
            agent_max_context_chars=_positive_int_from_env(
                "VERIREPO_AGENT_MAX_CONTEXT_CHARS", 60_000
            ),
            agent_max_tool_result_chars=_positive_int_from_env(
                "VERIREPO_AGENT_MAX_TOOL_RESULT_CHARS", 16_000
            ),
            agent_max_read_lines=_positive_int_from_env("VERIREPO_AGENT_MAX_READ_LINES", 80),
            planning_max_steps=_bounded_positive_int_from_env(
                "VERIREPO_PLANNING_MAX_STEPS", 10, maximum=20
            ),
            planning_max_evidence=_bounded_positive_int_from_env(
                "VERIREPO_PLANNING_MAX_EVIDENCE", 8, maximum=20
            ),
            planning_max_issue_chars=_bounded_positive_int_from_env(
                "VERIREPO_PLANNING_MAX_ISSUE_CHARS", 12_000, maximum=50_000
            ),
            model_provider=provider,
            ollama_model=ollama_model,
            ollama_base_url=_nonempty_env("VERIREPO_OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
            allow_remote_ollama=_bool_from_env("VERIREPO_ALLOW_REMOTE_OLLAMA", default=False),
            gemini_model=gemini_model,
            temporary_parent=temp_parent,
        )
