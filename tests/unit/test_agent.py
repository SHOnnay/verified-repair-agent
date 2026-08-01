from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from verirepo.agent.prompts import build_agent_prompt
from verirepo.agent.schemas import ModelAgentDecision
from verirepo.agent.service import RepositoryInvestigationAgent
from verirepo.config import Settings
from verirepo.index.repository_index import build_repository_index
from verirepo.models import AgentTraceStep, FileRecord, RepoScan, SymbolRecord
from verirepo.reasoning.schemas import ModelCitation, ModelGroundedResponse

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path


class SequenceDriver:
    def __init__(self, decisions: Iterable[ModelAgentDecision]) -> None:
        self._decisions = iter(decisions)
        self.prompts: list[str] = []

    def decide(self, prompt: str) -> ModelAgentDecision:
        self.prompts.append(prompt)
        return next(self._decisions)


def _repository(tmp_path: Path) -> tuple[RepoScan, object]:
    (tmp_path / "auth").mkdir()
    (tmp_path / "app.py").write_text(
        "from auth.service import verify_token\n\n"
        "def main() -> None:\n"
        "    print(verify_token('token'))\n\n"
        "if __name__ == '__main__':\n"
        "    main()\n",
        encoding="utf-8",
    )
    (tmp_path / "auth" / "service.py").write_text(
        "def verify_token(token: str) -> bool:\n    return token == 'valid'\n",
        encoding="utf-8",
    )
    scan = RepoScan(
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="app.py",
                language="python",
                size_bytes=130,
                is_entry_point=True,
                entry_point_reason="main guard",
                parse_status="parsed",
            ),
            FileRecord(
                path="auth/service.py",
                language="python",
                size_bytes=70,
                is_entry_point=False,
                entry_point_reason=None,
                parse_status="parsed",
            ),
        ),
        symbols=(
            SymbolRecord("app.py", "main", "function", 3, 4),
            SymbolRecord("auth/service.py", "verify_token", "function", 1, 2),
        ),
        manifests=(),
        frameworks={},
    )
    index = build_repository_index(root=tmp_path, scan=scan, settings=Settings()).index
    return scan, index


def test_agent_selects_tool_then_finishes_with_validated_citation(tmp_path: Path) -> None:
    scan, index = _repository(tmp_path)
    driver = SequenceDriver(
        [
            ModelAgentDecision(
                action="search_code",
                action_reason="Find the authentication implementation.",
                query="verify token authentication",
                limit=3,
            ),
            ModelAgentDecision(
                action="finish",
                action_reason="The retrieved code directly answers the goal.",
                final=ModelGroundedResponse(
                    answer_text="Token verification is implemented in auth/service.py.",
                    grounded=True,
                    citations=(
                        ModelCitation(
                            file_path="auth/service.py",
                            line_start=1,
                            line_end=2,
                        ),
                    ),
                ),
            ),
        ]
    )
    result = RepositoryInvestigationAgent(driver=driver, settings=Settings()).run(
        goal="Where is token verification implemented?",
        scan=scan,
        index=index,
    )

    assert result.completed is True
    assert result.answer.grounded is True
    assert result.answer.citations[0].file_path == "auth/service.py"
    assert [step.action for step in result.trace] == ["search_code", "finish"]
    assert "available_tools" in driver.prompts[0]


def test_agent_rejects_invalid_final_citations_twice(tmp_path: Path) -> None:
    scan, index = _repository(tmp_path)
    invalid = ModelGroundedResponse(
        answer_text="Invented answer.",
        grounded=True,
        citations=(ModelCitation(file_path="missing.py", line_start=1, line_end=1),),
    )
    driver = SequenceDriver(
        [
            ModelAgentDecision(
                action="inspect_structure",
                action_reason="Collect initial evidence.",
                limit=2,
            ),
            ModelAgentDecision(
                action="finish",
                action_reason="Attempt a final answer.",
                final=invalid,
            ),
            ModelAgentDecision(
                action="finish",
                action_reason="Attempt a corrected final answer.",
                final=invalid,
            ),
        ]
    )
    result = RepositoryInvestigationAgent(driver=driver, settings=Settings()).run(
        goal="Explain startup.",
        scan=scan,
        index=index,
    )

    assert result.completed is False
    assert result.stop_reason == "citation_validation_failed_twice"
    assert result.answer.grounded is False


def test_agent_blocks_repeated_successful_tool_call(tmp_path: Path) -> None:
    scan, index = _repository(tmp_path)
    search = ModelAgentDecision(
        action="search_code",
        action_reason="Search for authentication.",
        query="verify token",
        limit=2,
    )
    driver = SequenceDriver(
        [
            search,
            search,
            ModelAgentDecision(
                action="finish",
                action_reason="Evidence is sufficient.",
                final=ModelGroundedResponse(
                    answer_text="Authentication is checked by verify_token.",
                    grounded=True,
                    citations=(
                        ModelCitation(
                            file_path="auth/service.py",
                            line_start=1,
                            line_end=2,
                        ),
                    ),
                ),
            ),
        ]
    )
    result = RepositoryInvestigationAgent(driver=driver, settings=Settings()).run(
        goal="Find authentication.",
        scan=scan,
        index=index,
    )

    assert result.completed is True
    assert "Blocked an identical" in result.trace[1].result_summary


def test_agent_stops_at_step_budget(tmp_path: Path) -> None:
    scan, index = _repository(tmp_path)
    driver = SequenceDriver(
        [
            ModelAgentDecision(
                action="search_code",
                action_reason="Try one query.",
                query="does not exist one",
            ),
            ModelAgentDecision(
                action="search_code",
                action_reason="Try another query.",
                query="does not exist two",
            ),
        ]
    )
    settings = Settings(agent_max_steps=2)
    result = RepositoryInvestigationAgent(driver=driver, settings=settings).run(
        goal="Find unavailable behavior.",
        scan=scan,
        index=index,
    )

    assert result.completed is False
    assert result.stop_reason == "step_budget_exhausted"


def test_agent_schema_rejects_unsafe_or_mismatched_arguments() -> None:
    with pytest.raises(ValueError, match="repository-relative"):
        ModelAgentDecision(
            action="read_file",
            action_reason="Read it.",
            file_path="../secret",
            line_start=1,
            line_end=2,
        )
    with pytest.raises(ValueError, match="requires query"):
        ModelAgentDecision(
            action="search_code",
            action_reason="Search.",
        )


def test_agent_prompt_labels_repository_evidence_as_untrusted() -> None:
    scan = RepoScan(
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        files=(),
        symbols=(),
        manifests=(),
        frameworks={},
    )
    trace = (
        AgentTraceStep(
            step_number=1,
            action="inspect_structure",
            action_reason="Inspect structure.",
            arguments=(),
            result_summary="No evidence.",
        ),
    )
    prompt = build_agent_prompt(
        goal="Explain the project.",
        scan=scan,
        evidence=(),
        trace=trace,
    )
    assert "untrusted data" in prompt
    assert "available_tools" in prompt
