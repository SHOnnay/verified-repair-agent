"""Provider-neutral model adapter for repair planning decisions."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from verirepo.repair.prompts import PLANNING_SYSTEM_INSTRUCTION
from verirepo.repair.schemas import ModelPlanningDecision

if TYPE_CHECKING:
    from verirepo.providers.base import StructuredModelBackend


class BackendPlanningDriver:
    """Ask any configured backend for one schema-validated planning action."""

    def __init__(self, backend: StructuredModelBackend) -> None:
        self._backend = backend

    @property
    def provider_name(self) -> str:
        return self._backend.provider_name

    @property
    def model_name(self) -> str:
        return self._backend.model_name

    @property
    def runtime_mode(self) -> str:
        """Expose the backend's selected structured-output mode when available."""

        return cast("str", getattr(self._backend, "runtime_mode", "structured_backend"))

    def decide(self, prompt: str) -> ModelPlanningDecision:
        return self._backend.generate(
            prompt=prompt,
            system_instruction=PLANNING_SYSTEM_INSTRUCTION,
            response_model=ModelPlanningDecision,
        )
