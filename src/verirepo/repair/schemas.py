"""Strict model-facing schemas for the repair planning agent."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

if TYPE_CHECKING:
    from collections.abc import Mapping

PlanningAction = Literal[
    "inspect_structure",
    "search_code",
    "find_symbol",
    "read_file",
    "search_tests",
    "finish_plan",
    "request_human_input",
    "stop_insufficient_evidence",
]

_CONTROL_CHAR_FLOOR = 32
_DELETE_CHAR_CODEPOINT = 127


def _validate_safe_text(value: str) -> str:
    if any(
        (ord(character) < _CONTROL_CHAR_FLOOR and character not in {"\n", "\t"})
        or ord(character) == _DELETE_CHAR_CODEPOINT
        for character in value
    ):
        msg = "text must not contain unsafe control characters"
        raise ValueError(msg)
    return value


class ModelEvidenceCitation(BaseModel):
    """Reference an evidence identifier already supplied by deterministic tools."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    evidence_id: str = Field(pattern=r"^E[1-9][0-9]*$")
    reason: str = Field(min_length=1, max_length=500)

    _safe_reason = field_validator("reason")(_validate_safe_text)


class ModelHypothesis(BaseModel):
    """Model proposal for one root-cause hypothesis."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    hypothesis_id: str = Field(pattern=r"^H[1-9][0-9]*$")
    summary: str = Field(min_length=1, max_length=1_000)
    mechanism: str = Field(min_length=1, max_length=2_000)
    confidence: float = Field(ge=0.0, le=1.0)
    supporting_evidence: list[ModelEvidenceCitation] = Field(min_length=1, max_length=8)
    contradicting_evidence: list[ModelEvidenceCitation] = Field(default_factory=list, max_length=4)
    unknowns: list[str] = Field(default_factory=list, max_length=8)

    _safe_summary = field_validator("summary", "mechanism")(_validate_safe_text)
    _safe_unknowns = field_validator("unknowns")(
        lambda values: [_validate_safe_text(value) for value in values]
    )


class ModelPlannedChange(BaseModel):
    """Model proposal for a minimal change intent, never patch text."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    file_path: str = Field(min_length=1, max_length=1_024)
    symbol: str | None = Field(default=None, max_length=512)
    change_type: Literal["modify", "add_test", "modify_test", "configuration"]
    intent: str = Field(min_length=1, max_length=1_500)
    rationale: str = Field(min_length=1, max_length=2_000)
    supporting_evidence: list[ModelEvidenceCitation] = Field(min_length=1, max_length=8)
    estimated_scope: Literal["small", "medium", "large"]

    _safe_text = field_validator("symbol", "intent", "rationale")(
        lambda value: None if value is None else _validate_safe_text(value)
    )

    @field_validator("file_path")
    @classmethod
    def validate_file_path(cls, value: str) -> str:
        _validate_safe_text(value)
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts or str(path) != value:
            msg = "file_path must be normalized and repository-relative"
            raise ValueError(msg)
        return value


class ModelVerificationStep(BaseModel):
    """Model proposal for a later deterministic verification action."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    step_id: str = Field(pattern=r"^V[1-9][0-9]*$")
    kind: Literal[
        "reproduce",
        "regression_test",
        "targeted_test",
        "test_suite",
        "lint",
        "type_check",
        "security_check",
        "manual_review",
    ]
    description: str = Field(min_length=1, max_length=1_500)
    target: str | None = Field(default=None, max_length=1_024)
    required: bool = True
    expected_signal: str = Field(min_length=1, max_length=1_000)

    _safe_text = field_validator("description", "target", "expected_signal")(
        lambda value: None if value is None else _validate_safe_text(value)
    )


class ModelRepairPlan(BaseModel):
    """Model-authored plan that must pass deterministic local validation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    hypotheses: list[ModelHypothesis] = Field(min_length=1, max_length=3)
    preferred_hypothesis_id: str = Field(pattern=r"^H[1-9][0-9]*$")
    planned_changes: list[ModelPlannedChange] = Field(min_length=1, max_length=5)
    verification_steps: list[ModelVerificationStep] = Field(min_length=1, max_length=12)
    risks: list[str] = Field(default_factory=list, max_length=10)
    assumptions: list[str] = Field(default_factory=list, max_length=10)
    open_questions: list[str] = Field(default_factory=list, max_length=10)

    _safe_lists = field_validator("risks", "assumptions", "open_questions")(
        lambda values: [_validate_safe_text(value) for value in values]
    )

    @model_validator(mode="after")
    def validate_preferred_hypothesis(self) -> ModelRepairPlan:
        identifiers = {item.hypothesis_id for item in self.hypotheses}
        if self.preferred_hypothesis_id not in identifiers:
            msg = "preferred_hypothesis_id must identify a supplied hypothesis"
            raise ValueError(msg)
        return self


class ModelPlanningDecision(BaseModel):
    """One model-selected read-only action or terminal planning result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    action: PlanningAction
    action_reason: str = Field(min_length=1, max_length=500)
    query: str | None = Field(default=None, max_length=4_000)
    limit: int | None = Field(default=None, ge=1, le=10)
    file_path: str | None = Field(default=None, max_length=1_024)
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    plan: ModelRepairPlan | None = None
    message: str | None = Field(default=None, max_length=2_000)
    questions: list[str] = Field(default_factory=list, max_length=8)

    _safe_text = field_validator("action_reason", "query", "message")(
        lambda value: None if value is None else _validate_safe_text(value)
    )
    _safe_questions = field_validator("questions")(
        lambda values: [_validate_safe_text(value) for value in values]
    )

    @field_validator("file_path")
    @classmethod
    def validate_file_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        _validate_safe_text(value)
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts or str(path) != value:
            msg = "file_path must be normalized and repository-relative"
            raise ValueError(msg)
        return value

    @model_validator(mode="after")
    def validate_action_fields(self) -> ModelPlanningDecision:
        tool_values = {
            "query": self.query,
            "limit": self.limit,
            "file_path": self.file_path,
            "line_start": self.line_start,
            "line_end": self.line_end,
        }
        terminal_values = {
            "plan": self.plan,
            "message": self.message,
            "questions": self.questions or None,
        }

        def reject_present(values: Mapping[str, object | None], *, allowed: set[str]) -> None:
            unexpected = sorted(
                name for name, value in values.items() if name not in allowed and value is not None
            )
            if unexpected:
                joined = ", ".join(unexpected)
                msg = f"{self.action} received incompatible field(s): {joined}"
                raise ValueError(msg)

        if self.action in {"search_code", "find_symbol", "search_tests"}:
            if self.query is None or not self.query.strip():
                msg = f"{self.action} requires query"
                raise ValueError(msg)
            reject_present(tool_values, allowed={"query", "limit"})
            reject_present(terminal_values, allowed=set())
        elif self.action == "read_file":
            if self.file_path is None or self.line_start is None or self.line_end is None:
                msg = "read_file requires file_path, line_start, and line_end"
                raise ValueError(msg)
            if self.line_end < self.line_start:
                msg = "line_end must be greater than or equal to line_start"
                raise ValueError(msg)
            reject_present(
                tool_values,
                allowed={"file_path", "line_start", "line_end"},
            )
            reject_present(terminal_values, allowed=set())
        elif self.action == "inspect_structure":
            reject_present(tool_values, allowed={"limit"})
            reject_present(terminal_values, allowed=set())
        elif self.action == "finish_plan":
            if self.plan is None:
                msg = "finish_plan requires plan"
                raise ValueError(msg)
            reject_present(tool_values, allowed=set())
            reject_present(terminal_values, allowed={"plan"})
        elif self.action == "request_human_input":
            if self.message is None or not self.questions:
                msg = "request_human_input requires message and at least one question"
                raise ValueError(msg)
            reject_present(tool_values, allowed=set())
            reject_present(terminal_values, allowed={"message", "questions"})
        elif self.action == "stop_insufficient_evidence":
            if self.message is None:
                msg = "stop_insufficient_evidence requires message"
                raise ValueError(msg)
            reject_present(tool_values, allowed=set())
            reject_present(terminal_values, allowed={"message"})
        return self
