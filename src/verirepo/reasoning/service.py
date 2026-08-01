"""Grounded reasoning workflow with one citation-repair attempt."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from verirepo.errors import CitationValidationError
from verirepo.models import EvidenceChunk, GroundedAnswer, RepoScan
from verirepo.reasoning.citations import validate_grounded_response
from verirepo.reasoning.prompts import build_reasoning_prompt, build_repair_prompt

if TYPE_CHECKING:
    from verirepo.reasoning.schemas import ModelGroundedResponse


class StructuredReasoner(Protocol):
    """Small provider-independent boundary required by the reasoning service."""

    def generate(self, prompt: str) -> ModelGroundedResponse:
        """Return one locally validated structured response."""


class GroundedReasoningService:
    """Connect prompt construction, provider output, and citation enforcement."""

    def __init__(self, reasoner: StructuredReasoner) -> None:
        self._reasoner = reasoner

    def answer(
        self,
        *,
        task: str,
        user_input: str,
        scan: RepoScan,
        evidence: tuple[EvidenceChunk, ...],
    ) -> GroundedAnswer:
        if not evidence:
            return GroundedAnswer(
                answer_text="I could not find repository evidence relevant to this request.",
                citations=(),
                grounded=False,
                refusal_reason="No retrievable evidence matched the request.",
            )

        prompt = build_reasoning_prompt(
            task=task,
            user_input=user_input,
            scan=scan,
            evidence=evidence,
        )
        first = self._reasoner.generate(prompt)
        try:
            return validate_grounded_response(response=first, evidence=evidence, scan=scan)
        except CitationValidationError as first_error:
            repair_prompt = build_repair_prompt(
                original_prompt=prompt,
                validation_error=str(first_error),
            )
            repaired = self._reasoner.generate(repair_prompt)
            try:
                return validate_grounded_response(
                    response=repaired,
                    evidence=evidence,
                    scan=scan,
                )
            except CitationValidationError as second_error:
                return GroundedAnswer(
                    answer_text=(
                        "I could not produce an answer whose citations passed "
                        "deterministic validation."
                    ),
                    citations=(),
                    grounded=False,
                    refusal_reason=str(second_error),
                )
