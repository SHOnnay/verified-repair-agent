"""Stateless application workflows for public VeriRepo commands."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from verirepo.agent.backend import BackendAgentDriver
from verirepo.agent.service import AgentDecisionDriver, RepositoryInvestigationAgent
from verirepo.config import Settings
from verirepo.index import build_repository_index
from verirepo.providers import create_model_backend
from verirepo.reasoning.backend import BackendReasoner
from verirepo.reasoning.service import GroundedReasoningService, StructuredReasoner
from verirepo.repair import BackendPlanningDriver, RepairPlanningAgent, normalize_issue
from verirepo.repair.service import PlanningDecisionDriver
from verirepo.reporting import (
    render_analysis_report,
    render_investigation_report,
    render_localization_report,
    render_question_report,
    render_repair_plan_report,
)
from verirepo.repository.clone import clone_repository
from verirepo.repository.scan import scan_cloned_repository
from verirepo.repository.url import validate_repository_url

if TYPE_CHECKING:
    from pathlib import Path

    from verirepo.models import GroundedAnswer, RepoScan
    from verirepo.repair.contracts import RepairPlanningResult

ReasonerFactory = Callable[[Settings], StructuredReasoner]
AgentDriverFactory = Callable[[Settings], AgentDecisionDriver]
PlanningDriverFactory = Callable[[Settings], PlanningDecisionDriver]


def _default_reasoner(settings: Settings) -> StructuredReasoner:
    return BackendReasoner(create_model_backend(settings))


def _default_agent_driver(settings: Settings) -> AgentDecisionDriver:
    return BackendAgentDriver(create_model_backend(settings))


def _default_planning_driver(settings: Settings) -> PlanningDecisionDriver:
    return BackendPlanningDriver(create_model_backend(settings))


class VeriRepoApplication:
    """Clone, scan, retrieve, reason, validate, and report in one stateless run."""

    def __init__(
        self,
        settings: Settings,
        *,
        reasoner_factory: ReasonerFactory = _default_reasoner,
        agent_driver_factory: AgentDriverFactory = _default_agent_driver,
        planning_driver_factory: PlanningDriverFactory = _default_planning_driver,
    ) -> None:
        self._settings = settings
        self._reasoner_factory = reasoner_factory
        self._agent_driver_factory = agent_driver_factory
        self._planning_driver_factory = planning_driver_factory

    def _reasoning_service(self) -> GroundedReasoningService:
        return GroundedReasoningService(self._reasoner_factory(self._settings))

    def analyze(self, repository_url: str) -> str:
        """Produce a deterministic and citation-grounded architecture report."""

        repository = validate_repository_url(repository_url)
        with clone_repository(repository, self._settings) as cloned:
            scan = self._scan(cloned.root, cloned.repository_url, cloned.commit_sha)
            index_result = build_repository_index(
                root=cloned.root,
                scan=scan,
                settings=self._settings,
            )
            evidence = index_result.index.architecture_evidence(limit=10)
            answer = self._reasoning_service().answer(
                task=(
                    "Explain the repository architecture for a new engineer. Identify "
                    "entry points, key modules, major data/control flow, dependencies, "
                    "and important boundaries. Do not claim runtime behavior."
                ),
                user_input="Create a concise repository onboarding overview.",
                scan=scan,
                evidence=evidence,
            )
        return render_analysis_report(
            scan=scan,
            answer=answer,
            index_warnings=index_result.warnings,
        )

    def ask(self, repository_url: str, question: str) -> str:
        """Answer one repository question with validated source citations."""

        repository = validate_repository_url(repository_url)
        with clone_repository(repository, self._settings) as cloned:
            scan = self._scan(cloned.root, cloned.repository_url, cloned.commit_sha)
            index_result = build_repository_index(
                root=cloned.root,
                scan=scan,
                settings=self._settings,
            )
            evidence = index_result.index.rank(question, limit=8)
            answer = self._reasoning_service().answer(
                task="Answer the engineer's question using only repository evidence.",
                user_input=question,
                scan=scan,
                evidence=evidence,
            )
        return render_question_report(
            scan=scan,
            question=question,
            answer=answer,
            index_warnings=index_result.warnings,
        )

    def localize(self, repository_url: str, issue: str) -> str:
        """Rank likely files and explain the evidence relevant to an issue."""

        repository = validate_repository_url(repository_url)
        with clone_repository(repository, self._settings) as cloned:
            scan = self._scan(cloned.root, cloned.repository_url, cloned.commit_sha)
            index_result = build_repository_index(
                root=cloned.root,
                scan=scan,
                settings=self._settings,
            )
            evidence = index_result.index.rank(issue, limit=10)
            answer: GroundedAnswer = self._reasoning_service().answer(
                task=(
                    "Explain which supplied files are most likely relevant to the issue. "
                    "Tie every recommendation to concrete filename, symbol, or term "
                    "evidence. Do not claim that a root cause has been proven."
                ),
                user_input=issue,
                scan=scan,
                evidence=evidence,
            )
        return render_localization_report(
            scan=scan,
            issue=issue,
            ranked_evidence=evidence,
            answer=answer,
            index_warnings=index_result.warnings,
        )

    def investigate(self, repository_url: str, goal: str) -> str:
        """Run a bounded read-only agent that chooses repository inspection tools."""

        repository = validate_repository_url(repository_url)
        with clone_repository(repository, self._settings) as cloned:
            scan = self._scan(cloned.root, cloned.repository_url, cloned.commit_sha)
            index_result = build_repository_index(
                root=cloned.root,
                scan=scan,
                settings=self._settings,
            )
            agent = RepositoryInvestigationAgent(
                driver=self._agent_driver_factory(self._settings),
                settings=self._settings,
            )
            result = agent.run(goal=goal, scan=scan, index=index_result.index)
        return render_investigation_report(
            scan=scan,
            goal=goal,
            result=result,
            index_warnings=index_result.warnings,
        )

    def plan_result(
        self,
        repository_url: str,
        issue_text: str,
        *,
        source: str = "cli",
    ) -> RepairPlanningResult:
        """Return an immutable repair-planning result without changing repository files."""

        issue = normalize_issue(
            issue_text,
            max_chars=self._settings.planning_max_issue_chars,
            source=source,
        )
        repository = validate_repository_url(repository_url)
        with clone_repository(repository, self._settings) as cloned:
            scan = self._scan(cloned.root, cloned.repository_url, cloned.commit_sha)
            index_result = build_repository_index(
                root=cloned.root,
                scan=scan,
                settings=self._settings,
            )
            planner = RepairPlanningAgent(
                driver=self._planning_driver_factory(self._settings),
                settings=self._settings,
            )
            return planner.run(
                issue=issue,
                scan=scan,
                index=index_result.index,
                warnings=index_result.warnings,
            )

    def plan(self, repository_url: str, issue_text: str, *, source: str = "cli") -> str:
        """Render an evidence-backed repair plan without executing or modifying code."""

        return render_repair_plan_report(
            self.plan_result(repository_url, issue_text, source=source)
        )

    def _scan(self, root: Path, repository_url: str, commit_sha: str) -> RepoScan:
        return scan_cloned_repository(
            root=root,
            repository_url=repository_url,
            commit_sha=commit_sha,
            settings=self._settings,
        )
