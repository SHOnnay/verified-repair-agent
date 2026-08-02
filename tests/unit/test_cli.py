from __future__ import annotations

from typing import TYPE_CHECKING

from typer.testing import CliRunner

from verirepo import __version__
from verirepo.cli import app
from verirepo.providers.base import ProviderHealth
from verirepo.repair.contracts import (
    IssueInput,
    PlanningOutcome,
    RepairPlan,
    RepairPlanningResult,
    RepairRunRecord,
)

if TYPE_CHECKING:
    from pathlib import Path

runner = CliRunner()


def _planning_result(
    outcome: PlanningOutcome = PlanningOutcome.PLAN_READY,
) -> RepairPlanningResult:
    risks = () if outcome is PlanningOutcome.PLAN_READY else ("Need more evidence.",)
    plan = RepairPlan(
        run_id="vrp_test",
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        issue=IssueInput(body="Negative quantity startup issue"),
        hypotheses=(),
        preferred_hypothesis_id=None,
        planned_changes=(),
        verification_steps=(),
        risks=risks,
        assumptions=(),
        open_questions=(),
        outcome=outcome,
    )
    run = RepairRunRecord(
        run_id="vrp_test",
        created_at_utc="2026-08-01T00:00:00+00:00",
        completed_at_utc="2026-08-01T00:00:01+00:00",
        repo_url=plan.repo_url,
        commit_sha=plan.commit_sha,
        model_provider="ollama",
        model_name="qwen2.5:3b",
        runtime_mode="validated_json_fallback",
        planning_outcome=plan.outcome,
        step_count=1,
        evidence_count=1,
        warnings=(),
    )
    return RepairPlanningResult(plan=plan, run=run, trace=())


def test_version_command() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_dev_scan_rejects_invalid_url() -> None:
    result = runner.invoke(app, ["dev-scan", "https://evil.example/a/b"])
    assert result.exit_code == 2
    assert "github.com" in result.stderr


def test_help_lists_investigate_command() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "investigate" in result.stdout


def test_help_lists_doctor_command() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "doctor" in result.stdout


def test_help_lists_plan_command() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "plan" in result.stdout


def test_doctor_renders_provider_health(monkeypatch) -> None:
    class Backend:
        def health_check(self) -> ProviderHealth:
            return ProviderHealth(
                provider="ollama",
                model="test-model",
                ready=True,
                detail="ready",
                endpoint="http://127.0.0.1:11434",
                version="1.0",
                parameter_size="4B",
                quantization="Q4",
                context_length=8192,
                native_schema_supported=True,
                fallback_json_supported=True,
                runtime_mode="validated_json_fallback",
                native_schema_detail="native ok",
                fallback_json_detail="fallback ok",
            )

    monkeypatch.setattr("verirepo.cli.create_model_backend", lambda _settings: Backend())
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "Provider: ollama" in result.stdout
    assert "Model: test-model" in result.stdout
    assert "Model context: 8192" in result.stdout
    assert "Selected runtime mode: validated_json_fallback" in result.stdout


def test_plan_command_writes_markdown_and_json(monkeypatch, tmp_path: Path) -> None:
    class FakeApplication:
        def __init__(self, _settings) -> None:
            pass

        def plan_result(
            self,
            repository_url: str,
            issue_text: str,
            *,
            source: str = "cli",
        ) -> RepairPlanningResult:
            assert repository_url == "https://github.com/example/project"
            assert issue_text == "Negative quantity startup issue"
            assert source == "cli"
            return _planning_result()

    monkeypatch.setattr("verirepo.cli.VeriRepoApplication", FakeApplication)
    output = tmp_path / "repair-plan.md"
    json_output = tmp_path / "repair-run.json"
    result = runner.invoke(
        app,
        [
            "plan",
            "https://github.com/example/project",
            "--issue",
            "Negative quantity startup issue",
            "--output",
            str(output),
            "--json-output",
            str(json_output),
        ],
    )
    assert result.exit_code == 0
    assert output.read_text(encoding="utf-8").startswith("# Repair Planning Report")
    assert '"planning_outcome": "plan_ready"' in json_output.read_text(encoding="utf-8")
    assert "Report written to" in result.stdout
    assert "Run record written to" in result.stdout


def test_plan_command_rejects_same_output_paths(tmp_path: Path) -> None:
    target = tmp_path / "same-path.md"
    result = runner.invoke(
        app,
        [
            "plan",
            "https://github.com/example/project",
            "--issue",
            "Negative quantity startup issue",
            "--output",
            str(target),
            "--json-output",
            str(target),
        ],
    )
    assert result.exit_code == 2
    assert "different paths" in result.stderr


def test_plan_command_returns_analysis_exit_code(monkeypatch) -> None:
    class FakeApplication:
        def __init__(self, _settings) -> None:
            pass

        def plan_result(
            self,
            _repository_url: str,
            _issue_text: str,
            *,
            source: str = "cli",
        ) -> RepairPlanningResult:
            assert source == "cli"
            return _planning_result(PlanningOutcome.INSUFFICIENT_EVIDENCE)

    monkeypatch.setattr("verirepo.cli.VeriRepoApplication", FakeApplication)
    result = runner.invoke(
        app,
        [
            "plan",
            "https://github.com/example/project",
            "--issue",
            "Negative quantity startup issue",
        ],
    )
    assert result.exit_code == 6
    assert "Repair planning ended with insufficient_evidence" in result.stderr
