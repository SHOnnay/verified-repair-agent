from __future__ import annotations

import pytest
from pydantic import ValidationError

from verirepo.errors import CitationValidationError
from verirepo.models import EvidenceChunk, FileRecord, RepoScan
from verirepo.reasoning.citations import validate_grounded_response
from verirepo.reasoning.schemas import ModelCitation, ModelGroundedResponse


def _scan() -> RepoScan:
    return RepoScan(
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="app.py",
                language="python",
                size_bytes=30,
                is_entry_point=False,
                entry_point_reason=None,
                parse_status="parsed",
            ),
        ),
        symbols=(),
        manifests=(),
        frameworks={},
    )


def _evidence() -> tuple[EvidenceChunk, ...]:
    return (EvidenceChunk("app.py", 10, 12, "alpha\nbeta\ngamma", "term_match", 2.0),)


def test_valid_citation_is_materialized_from_real_evidence() -> None:
    response = ModelGroundedResponse(
        answer_text="The relevant value is beta.",
        grounded=True,
        citations=(ModelCitation(file_path="app.py", line_start=11, line_end=11),),
    )
    answer = validate_grounded_response(response=response, evidence=_evidence(), scan=_scan())
    assert answer.grounded is True
    assert answer.citations[0].content == "beta"


def test_duplicate_citations_are_deduplicated() -> None:
    citation = ModelCitation(file_path="app.py", line_start=10, line_end=10)
    response = ModelGroundedResponse(
        answer_text="Alpha.", grounded=True, citations=(citation, citation)
    )
    answer = validate_grounded_response(response=response, evidence=_evidence(), scan=_scan())
    assert len(answer.citations) == 1


def test_citation_to_unknown_file_is_rejected() -> None:
    response = ModelGroundedResponse(
        answer_text="Invented.",
        grounded=True,
        citations=(ModelCitation(file_path="missing.py", line_start=1, line_end=1),),
    )
    with pytest.raises(CitationValidationError, match="absent"):
        validate_grounded_response(response=response, evidence=_evidence(), scan=_scan())


def test_citation_outside_supplied_window_is_rejected() -> None:
    response = ModelGroundedResponse(
        answer_text="Outside.",
        grounded=True,
        citations=(ModelCitation(file_path="app.py", line_start=1, line_end=2),),
    )
    with pytest.raises(CitationValidationError, match="outside"):
        validate_grounded_response(response=response, evidence=_evidence(), scan=_scan())


def test_ungrounded_response_passes_without_citations() -> None:
    response = ModelGroundedResponse(
        answer_text="Not found.",
        grounded=False,
        refusal_reason="Evidence is insufficient.",
    )
    answer = validate_grounded_response(response=response, evidence=_evidence(), scan=_scan())
    assert answer.grounded is False
    assert answer.citations == ()


def test_schema_rejects_reversed_range_and_invalid_grounding_shape() -> None:
    with pytest.raises(ValidationError):
        ModelCitation(file_path="app.py", line_start=5, line_end=4)
    with pytest.raises(ValidationError):
        ModelGroundedResponse(answer_text="Claim", grounded=True, citations=())
    with pytest.raises(ValidationError):
        ModelGroundedResponse(
            answer_text="No claim",
            grounded=False,
            citations=(ModelCitation(file_path="app.py", line_start=1, line_end=1),),
            refusal_reason="No",
        )
