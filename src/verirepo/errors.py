"""Application error hierarchy and stable process exit codes."""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    """Stable command-line exit codes."""

    SUCCESS = 0
    INVALID_INPUT = 2
    CONFIGURATION = 3
    NETWORK_OR_CLONE = 4
    UNSAFE_REPOSITORY = 5
    ANALYSIS = 6
    PROVIDER = 7
    INTERNAL = 10


class VeriRepoError(Exception):
    """Base class for expected user-facing failures."""

    exit_code = ExitCode.INTERNAL


class InputValidationError(VeriRepoError):
    """Raised when user-supplied input violates a public contract."""

    exit_code = ExitCode.INVALID_INPUT


class ConfigurationError(VeriRepoError):
    """Raised for missing or invalid local configuration."""

    exit_code = ExitCode.CONFIGURATION


class CloneError(VeriRepoError):
    """Raised when Git cannot safely clone or inspect a repository."""

    exit_code = ExitCode.NETWORK_OR_CLONE


class CloneTimeoutError(CloneError):
    """Raised when a Git operation exceeds its configured timeout."""


class ProcessOutputLimitError(CloneError):
    """Raised when a Git process produces more output than allowed."""


class UnsafeRepositoryError(VeriRepoError):
    """Raised when repository contents violate a security boundary."""

    exit_code = ExitCode.UNSAFE_REPOSITORY


class RepositoryLimitError(UnsafeRepositoryError):
    """Raised when a repository exceeds a configured resource limit."""


class AnalysisError(VeriRepoError):
    """Raised when deterministic repository analysis cannot continue."""

    exit_code = ExitCode.ANALYSIS


class CitationValidationError(AnalysisError):
    """Raised when a model response references unsupported repository evidence."""


class ProviderError(VeriRepoError):
    """Raised when the configured model provider cannot return a valid response."""

    exit_code = ExitCode.PROVIDER
