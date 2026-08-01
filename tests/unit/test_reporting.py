from __future__ import annotations

from verirepo.models import EvidenceChunk, FileRecord, GroundedAnswer, RepoScan
from verirepo.reporting.markdown import (
    render_analysis_report,
    render_localization_report,
    render_question_report,
)


def _scan() -> RepoScan:
    return RepoScan(
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="app|main.py",
                language="python",
                size_bytes=10,
                is_entry_point=True,
                entry_point_reason="main guard",
                parse_status="parsed",
            ),
        ),
        symbols=(),
        manifests=(),
        frameworks={"FastAPI": "source: FastAPI"},
        warnings=("one warning",),
    )


def _answer() -> GroundedAnswer:
    chunk = EvidenceChunk(
        "app|main.py",
        1,
        2,
        "value = 1\nprint(value)",
        "term_match",
        2.0,
    )
    return GroundedAnswer(
        answer_text="The file initializes the value.",
        citations=(chunk,),
        grounded=True,
    )


def test_render_analysis_report_contains_identity_and_boundary() -> None:
    report = render_analysis_report(
        scan=_scan(),
        answer=_answer(),
        index_warnings=("index warning",),
    )
    assert "# VeriRepo Architecture Report" in report
    assert "FastAPI" in report
    assert "static repository inspection" in report
    assert "app\\|main.py" in report
    assert "index warning" in report


def test_render_question_and_localization_reports() -> None:
    evidence = _answer().citations
    question = render_question_report(
        scan=_scan(),
        question="Where is the value?",
        answer=_answer(),
    )
    localized = render_localization_report(
        scan=_scan(),
        issue="Value is wrong",
        ranked_evidence=evidence,
        answer=_answer(),
    )
    assert "Repository Q&A" in question
    assert "Where is the value?" in question
    assert "Deterministic file ranking" in localized
    assert "2.0000" in localized


def test_ungrounded_answer_renders_reason() -> None:
    answer = GroundedAnswer(
        answer_text="Not found.",
        citations=(),
        grounded=False,
        refusal_reason="No evidence",
    )
    report = render_question_report(scan=_scan(), question="Unknown?", answer=answer)
    assert "Not grounded" in report
    assert "No evidence" in report
