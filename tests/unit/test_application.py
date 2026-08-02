from __future__ import annotations

import contextlib
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from verirepo.agent.schemas import ModelAgentDecision
from verirepo.application import service as service_module
from verirepo.application.service import VeriRepoApplication
from verirepo.config import Settings
from verirepo.models import EvidenceChunk, FileRecord, RepoScan
from verirepo.reasoning.schemas import ModelCitation, ModelGroundedResponse
from verirepo.repair.schemas import ModelPlanningDecision

if TYPE_CHECKING:
    from pathlib import Path


class FakeIndex:
    def __init__(self, evidence: tuple[EvidenceChunk, ...]) -> None:
        self.evidence = evidence

    def architecture_evidence(self, *, limit: int = 10) -> tuple[EvidenceChunk, ...]:
        assert limit == 10
        return self.evidence

    def rank(self, query: str, *, limit: int | None = None) -> tuple[EvidenceChunk, ...]:
        assert query
        assert limit in {3, 8, 10}
        return self.evidence

    def find_symbol(
        self,
        name: str,
        *,
        limit: int = 5,
        max_lines: int = 40,
    ) -> tuple[EvidenceChunk, ...]:
        assert name
        assert limit > 0
        assert max_lines > 0
        return self.evidence

    def read_file(
        self,
        file_path: str,
        *,
        line_start: int,
        line_end: int,
        max_lines: int,
    ) -> EvidenceChunk:
        assert file_path == "app.py"
        assert line_start == line_end == 1
        assert max_lines > 0
        return self.evidence[0]


class FakeReasoner:
    def generate(self, _prompt: str) -> ModelGroundedResponse:
        return ModelGroundedResponse(
            answer_text="Grounded explanation.",
            grounded=True,
            citations=(ModelCitation(file_path="app.py", line_start=1, line_end=1),),
        )


class FakeAgentDriver:
    def __init__(self) -> None:
        self._calls = 0

    def decide(self, _prompt: str) -> ModelAgentDecision:
        self._calls += 1
        if self._calls == 1:
            return ModelAgentDecision(
                action="search_code",
                action_reason="Find the startup code.",
                query="startup",
                limit=3,
            )
        return ModelAgentDecision(
            action="finish",
            action_reason="The evidence is sufficient.",
            final=ModelGroundedResponse(
                answer_text="Grounded agent explanation.",
                grounded=True,
                citations=(ModelCitation(file_path="app.py", line_start=1, line_end=1),),
            ),
        )


class FakePlanningDriver:
    provider_name = "fake"
    model_name = "fake-model"
    runtime_mode = "validated_json_fallback"

    def __init__(self) -> None:
        self._calls = 0

    def decide(self, _prompt: str) -> ModelPlanningDecision:
        self._calls += 1
        if self._calls == 1:
            return ModelPlanningDecision(
                action="search_code",
                action_reason="Gather startup evidence first.",
                query="startup",
                limit=3,
            )
        return ModelPlanningDecision.model_validate(
            {
                "action": "finish_plan",
                "action_reason": "Enough evidence for an analysis-only plan.",
                "plan": {
                    "hypotheses": [
                        {
                            "hypothesis_id": "H1",
                            "summary": "Startup happens in app.py.",
                            "mechanism": "The entry file contains the startup path.",
                            "confidence": 0.8,
                            "supporting_evidence": [
                                {"evidence_id": "E1", "reason": "Top-level startup symbol."}
                            ],
                            "contradicting_evidence": [],
                            "unknowns": [],
                        }
                    ],
                    "preferred_hypothesis_id": "H1",
                    "planned_changes": [
                        {
                            "file_path": "app.py",
                            "symbol": "main",
                            "change_type": "modify",
                            "intent": "Guard startup validation.",
                            "rationale": "The cited entrypoint is the likely change site.",
                            "supporting_evidence": [
                                {"evidence_id": "E1", "reason": "Startup logic is here."}
                            ],
                            "estimated_scope": "small",
                        }
                    ],
                    "verification_steps": [
                        {
                            "step_id": "V1",
                            "kind": "regression_test",
                            "description": "Add a startup regression test.",
                            "target": "tests/test_startup.py",
                            "required": True,
                            "expected_signal": (
                                "The regression test fails before the fix and passes after it."
                            ),
                        }
                    ],
                    "risks": [],
                    "assumptions": [],
                    "open_questions": [],
                },
            }
        )


@pytest.fixture
def patched_application(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> VeriRepoApplication:
    scan = RepoScan(
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="app.py",
                language="python",
                size_bytes=10,
                is_entry_point=True,
                entry_point_reason="main",
                parse_status="parsed",
            ),
        ),
        symbols=(),
        manifests=(),
        frameworks={},
    )
    evidence = (EvidenceChunk("app.py", 1, 1, "print('ok')", "term_match", 1.0),)

    @contextlib.contextmanager
    def fake_clone(_repository: object, _settings: Settings):
        yield SimpleNamespace(
            root=tmp_path,
            repository_url=scan.repo_url,
            commit_sha=scan.commit_sha,
        )

    monkeypatch.setattr(service_module, "clone_repository", fake_clone)
    monkeypatch.setattr(service_module, "scan_cloned_repository", lambda **_kwargs: scan)
    monkeypatch.setattr(
        service_module,
        "build_repository_index",
        lambda **_kwargs: SimpleNamespace(index=FakeIndex(evidence), warnings=()),
    )
    return VeriRepoApplication(
        Settings(),
        reasoner_factory=lambda _settings: FakeReasoner(),
        agent_driver_factory=lambda _settings: FakeAgentDriver(),
        planning_driver_factory=lambda _settings: FakePlanningDriver(),
    )


def test_application_runs_all_public_workflows(
    patched_application: VeriRepoApplication,
) -> None:
    url = "https://github.com/example/project"
    architecture = patched_application.analyze(url)
    question = patched_application.ask(url, "Where is startup?")
    localization = patched_application.localize(url, "Startup fails")
    investigation = patched_application.investigate(url, "Where is startup?")
    assert "Architecture Report" in architecture
    assert "Repository Q&A" in question
    assert "Issue Localization" in localization
    assert "Agent Investigation" in investigation
    assert "Grounded explanation" in architecture + question + localization
    assert "Grounded agent explanation" in investigation


def test_application_runs_planning_workflow(
    patched_application: VeriRepoApplication,
) -> None:
    url = "https://github.com/example/project"
    result = patched_application.plan_result(url, "Startup validation is broken")
    report = patched_application.plan(url, "Startup validation is broken")
    assert result.plan.outcome.value == "plan_ready"
    assert result.run.runtime_mode == "validated_json_fallback"
    assert "Repair Planning Report" in report
    assert "plan_ready" in report
