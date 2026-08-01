"""Provider-neutral structured model boundary."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, TypeVar

from pydantic import BaseModel

ModelT = TypeVar("ModelT", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class ProviderHealth:
    """Safe, user-facing provider readiness information."""

    provider: str
    model: str
    ready: bool
    detail: str
    endpoint: str | None = None
    version: str | None = None
    parameter_size: str | None = None
    quantization: str | None = None
    context_length: int | None = None
    native_schema_supported: bool | None = None
    fallback_json_supported: bool | None = None
    runtime_mode: str | None = None
    native_schema_detail: str | None = None
    fallback_json_detail: str | None = None


class StructuredModelBackend(Protocol):
    """Generate one schema-constrained response without exposing vendor details."""

    @property
    def provider_name(self) -> str:
        """Stable provider identifier."""

    @property
    def model_name(self) -> str:
        """Configured model identifier."""

    def generate(
        self,
        *,
        prompt: str,
        system_instruction: str,
        response_model: type[ModelT],
    ) -> ModelT:
        """Return a locally validated instance of ``response_model``."""

    def health_check(self) -> ProviderHealth:
        """Check configuration and provider/model availability without generation."""
