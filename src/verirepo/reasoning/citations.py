"""Deterministic validation and materialization of model-proposed citations."""

from __future__ import annotations

from typing import TYPE_CHECKING

from verirepo.errors import CitationValidationError
from verirepo.models import EvidenceChunk, GroundedAnswer, RepoScan

if TYPE_CHECKING:
    from verirepo.reasoning.schemas import ModelCitation, ModelGroundedResponse


def _materialize_citation(
    citation: ModelCitation,
    evidence: tuple[EvidenceChunk, ...],
) -> EvidenceChunk:
    candidates = [
        chunk
        for chunk in evidence
        if chunk.file_path == citation.file_path
        and chunk.line_start <= citation.line_start
        and citation.line_end <= chunk.line_end
    ]
    if not candidates:
        msg = (
            "Citation is outside the evidence supplied to the model: "
            f"{citation.file_path!r}:{citation.line_start}-{citation.line_end}"
        )
        raise CitationValidationError(msg)

    # Prefer the narrowest containing window when a path appears more than once.
    source = min(candidates, key=lambda item: item.line_end - item.line_start)
    lines = source.content.splitlines()
    relative_start = citation.line_start - source.line_start
    relative_end = citation.line_end - source.line_start + 1
    content = "\n".join(lines[relative_start:relative_end])
    return EvidenceChunk(
        file_path=citation.file_path,
        line_start=citation.line_start,
        line_end=citation.line_end,
        content=content,
        match_reason=source.match_reason,
        score=source.score,
    )


def validate_grounded_response(
    *,
    response: ModelGroundedResponse,
    evidence: tuple[EvidenceChunk, ...],
    scan: RepoScan,
) -> GroundedAnswer:
    """Reject invented paths/ranges and convert valid citations to real evidence."""

    if not response.grounded:
        return GroundedAnswer(
            answer_text=response.answer_text,
            citations=(),
            grounded=False,
            refusal_reason=response.refusal_reason,
        )

    repository_paths = {record.path for record in scan.files}
    materialized: list[EvidenceChunk] = []
    seen: set[tuple[str, int, int]] = set()
    for citation in response.citations:
        if citation.file_path not in repository_paths:
            msg = f"Citation references a file absent from RepoScan: {citation.file_path!r}"
            raise CitationValidationError(msg)
        key = (citation.file_path, citation.line_start, citation.line_end)
        if key in seen:
            continue
        seen.add(key)
        materialized.append(_materialize_citation(citation, evidence))

    if not materialized:
        msg_0 = "Grounded response had no unique valid citations."
        raise CitationValidationError(msg_0)
    return GroundedAnswer(
        answer_text=response.answer_text,
        citations=tuple(materialized),
        grounded=True,
        refusal_reason=None,
    )
