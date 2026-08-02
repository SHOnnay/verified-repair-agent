"""Strict, small-step model schemas for the repair planning agent."""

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
    "record_hypothesis",
    "record_planned_change",
    "record_verification_step",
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


def _validate_identifier_list(values: list[str], *, prefix: str) -> list[str]:
    seen: set[str] = set()
    for value in values:
        suffix = value[len(prefix) :] if value.startswith(prefix) else ""
        if not suffix or suffix.startswith("0") or not suffix.isdigit():
            msg = f"identifiers must use the {prefix}<positive-number> format"
            raise ValueError(msg)
        if value in seen:
            msg = "identifier lists must not contain duplicates"
            raise ValueError(msg)
        seen.add(value)
    return values


class ModelHypothesisRecord(BaseModel):
    """One small model-authored hypothesis record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    hypothesis_id: str = Field(pattern=r"^H[1-9][0-9]*$")
    summary: str = Field(min_length=1, max_length=1_000)
    mechanism: str = Field(min_length=1, max_length=2_000)
    confidence: float = Field(ge=0.0, le=1.0)
    supporting_evidence_ids: list[str] = Field(min_length=1, max_length=8)
    contradicting_evidence_ids: list[str] = Field(default_factory=list, max_length=4)
    unknowns: list[str] = Field(default_factory=list, max_length=8)

    _safe_summary = field_validator("summary", "mechanism")(_validate_safe_text)
    _safe_unknowns = field_validator("unknowns")(
        lambda values: [_validate_safe_text(value) for value in values]
    )

    @field_validator("supporting_evidence_ids", "contradicting_evidence_ids")
    @classmethod
    def validate_evidence_ids(cls, values: list[str]) -> list[str]:
        return _validate_identifier_list(values, prefix="E")


class ModelPlannedChangeRecord(BaseModel):
    """One model-authored change intent, never patch text."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    file_path: str = Field(min_length=1, max_length=1_024)
    symbol: str | None = Field(default=None, max_length=512)
    change_type: Literal["modify", "add_test", "modify_test", "configuration"]
    intent: str = Field(min_length=1, max_length=1_500)
    rationale: str = Field(min_length=1, max_length=2_000)
    supporting_evidence_ids: list[str] = Field(min_length=1, max_length=8)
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

    @field_validator("supporting_evidence_ids")
    @classmethod
    def validate_evidence_ids(cls, values: list[str]) -> list[str]:
        return _validate_identifier_list(values, prefix="E")


class ModelVerificationStepRecord(BaseModel):
    """One later deterministic verification requirement."""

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


def _reject_unexpected(
    action: str,
    values: Mapping[str, object | None],
    *,
    allowed: set[str],
) -> None:
    """Raise when a decision carries a field incompatible with its action."""

    unexpected = sorted(
        name for name, value in values.items() if name not in allowed and value is not None
    )
    if unexpected:
        joined = ", ".join(unexpected)
        msg = f"{action} received incompatible field(s): {joined}"
        raise ValueError(msg)


class ModelPlanningDecision(BaseModel):
    """One model-selected read action, ledger record, or terminal decision."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    action: PlanningAction
    action_reason: str = Field(min_length=1, max_length=500)
    query: str | None = Field(default=None, max_length=4_000)
    limit: int | None = Field(default=None, ge=1, le=10)
    file_path: str | None = Field(default=None, max_length=1_024)
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    hypothesis: ModelHypothesisRecord | None = None
    planned_change: ModelPlannedChangeRecord | None = None
    verification_step: ModelVerificationStepRecord | None = None
    preferred_hypothesis_id: str | None = Field(default=None, pattern=r"^H[1-9][0-9]*$")
    risks: list[str] = Field(default_factory=list, max_length=10)
    assumptions: list[str] = Field(default_factory=list, max_length=10)
    open_questions: list[str] = Field(default_factory=list, max_length=10)
    message: str | None = Field(default=None, max_length=2_000)
    questions: list[str] = Field(default_factory=list, max_length=8)

    _safe_text = field_validator("action_reason", "query", "message")(
        lambda value: None if value is None else _validate_safe_text(value)
    )
    _safe_lists = field_validator(
        "risks",
        "assumptions",
        "open_questions",
        "questions",
    )(lambda values: [_validate_safe_text(value) for value in values])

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
        record_values = {
            "hypothesis": self.hypothesis,
            "planned_change": self.planned_change,
            "verification_step": self.verification_step,
        }
        finish_values = {
            "preferred_hypothesis_id": self.preferred_hypothesis_id,
            "risks": self.risks or None,
            "assumptions": self.assumptions or None,
            "open_questions": self.open_questions or None,
        }
        terminal_values = {
            "message": self.message,
            "questions": self.questions or None,
        }

        if self.action in {"search_code", "find_symbol", "search_tests"}:
            self._validate_search_action(tool_values, record_values, finish_values, terminal_values)
        elif self.action == "read_file":
            self._validate_read_action(tool_values, record_values, finish_values, terminal_values)
        elif self.action == "inspect_structure":
            self._validate_inspect_action(
                tool_values, record_values, finish_values, terminal_values
            )
        elif self.action == "record_hypothesis":
            self._validate_record_hypothesis(
                tool_values, record_values, finish_values, terminal_values
            )
        elif self.action == "record_planned_change":
            self._validate_record_change(tool_values, record_values, finish_values, terminal_values)
        elif self.action == "record_verification_step":
            self._validate_record_verification(
                tool_values, record_values, finish_values, terminal_values
            )
        elif self.action == "finish_plan":
            self._validate_finish_action(tool_values, record_values, finish_values, terminal_values)
        elif self.action == "request_human_input":
            self._validate_human_input(tool_values, record_values, finish_values, terminal_values)
        elif self.action == "stop_insufficient_evidence":
            self._validate_stop_action(tool_values, record_values, finish_values, terminal_values)
        return self

    def _validate_search_action(
        self,
        tool_values: Mapping[str, object | None],
        record_values: Mapping[str, object | None],
        finish_values: Mapping[str, object | None],
        terminal_values: Mapping[str, object | None],
    ) -> None:
        if self.query is None or not self.query.strip():
            msg = f"{self.action} requires query"
            raise ValueError(msg)
        _reject_unexpected(self.action, tool_values, allowed={"query", "limit"})
        _reject_unexpected(self.action, record_values, allowed=set())
        _reject_unexpected(self.action, finish_values, allowed=set())
        _reject_unexpected(self.action, terminal_values, allowed=set())

    def _validate_read_action(
        self,
        tool_values: Mapping[str, object | None],
        record_values: Mapping[str, object | None],
        finish_values: Mapping[str, object | None],
        terminal_values: Mapping[str, object | None],
    ) -> None:
        if self.file_path is None or self.line_start is None or self.line_end is None:
            msg = "read_file requires file_path, line_start, and line_end"
            raise ValueError(msg)
        if self.line_end < self.line_start:
            msg = "line_end must be greater than or equal to line_start"
            raise ValueError(msg)
        _reject_unexpected(
            self.action, tool_values, allowed={"file_path", "line_start", "line_end"}
        )
        _reject_unexpected(self.action, record_values, allowed=set())
        _reject_unexpected(self.action, finish_values, allowed=set())
        _reject_unexpected(self.action, terminal_values, allowed=set())

    def _validate_inspect_action(
        self,
        tool_values: Mapping[str, object | None],
        record_values: Mapping[str, object | None],
        finish_values: Mapping[str, object | None],
        terminal_values: Mapping[str, object | None],
    ) -> None:
        _reject_unexpected(self.action, tool_values, allowed={"limit"})
        _reject_unexpected(self.action, record_values, allowed=set())
        _reject_unexpected(self.action, finish_values, allowed=set())
        _reject_unexpected(self.action, terminal_values, allowed=set())

    def _validate_record_hypothesis(
        self,
        tool_values: Mapping[str, object | None],
        record_values: Mapping[str, object | None],
        finish_values: Mapping[str, object | None],
        terminal_values: Mapping[str, object | None],
    ) -> None:
        if self.hypothesis is None:
            msg = "record_hypothesis requires hypothesis"
            raise ValueError(msg)
        _reject_unexpected(self.action, tool_values, allowed=set())
        _reject_unexpected(self.action, record_values, allowed={"hypothesis"})
        _reject_unexpected(self.action, finish_values, allowed=set())
        _reject_unexpected(self.action, terminal_values, allowed=set())

    def _validate_record_change(
        self,
        tool_values: Mapping[str, object | None],
        record_values: Mapping[str, object | None],
        finish_values: Mapping[str, object | None],
        terminal_values: Mapping[str, object | None],
    ) -> None:
        if self.planned_change is None:
            msg = "record_planned_change requires planned_change"
            raise ValueError(msg)
        _reject_unexpected(self.action, tool_values, allowed=set())
        _reject_unexpected(self.action, record_values, allowed={"planned_change"})
        _reject_unexpected(self.action, finish_values, allowed=set())
        _reject_unexpected(self.action, terminal_values, allowed=set())

    def _validate_record_verification(
        self,
        tool_values: Mapping[str, object | None],
        record_values: Mapping[str, object | None],
        finish_values: Mapping[str, object | None],
        terminal_values: Mapping[str, object | None],
    ) -> None:
        if self.verification_step is None:
            msg = "record_verification_step requires verification_step"
            raise ValueError(msg)
        _reject_unexpected(self.action, tool_values, allowed=set())
        _reject_unexpected(self.action, record_values, allowed={"verification_step"})
        _reject_unexpected(self.action, finish_values, allowed=set())
        _reject_unexpected(self.action, terminal_values, allowed=set())

    def _validate_finish_action(
        self,
        tool_values: Mapping[str, object | None],
        record_values: Mapping[str, object | None],
        finish_values: Mapping[str, object | None],
        terminal_values: Mapping[str, object | None],
    ) -> None:
        _reject_unexpected(self.action, tool_values, allowed=set())
        _reject_unexpected(self.action, record_values, allowed=set())
        _reject_unexpected(
            self.action,
            finish_values,
            allowed={
                "preferred_hypothesis_id",
                "risks",
                "assumptions",
                "open_questions",
            },
        )
        _reject_unexpected(self.action, terminal_values, allowed=set())

    def _validate_human_input(
        self,
        tool_values: Mapping[str, object | None],
        record_values: Mapping[str, object | None],
        finish_values: Mapping[str, object | None],
        terminal_values: Mapping[str, object | None],
    ) -> None:
        if self.message is None or not self.questions:
            msg = "request_human_input requires message and at least one question"
            raise ValueError(msg)
        _reject_unexpected(self.action, tool_values, allowed=set())
        _reject_unexpected(self.action, record_values, allowed=set())
        _reject_unexpected(self.action, finish_values, allowed=set())
        _reject_unexpected(self.action, terminal_values, allowed={"message", "questions"})

    def _validate_stop_action(
        self,
        tool_values: Mapping[str, object | None],
        record_values: Mapping[str, object | None],
        finish_values: Mapping[str, object | None],
        terminal_values: Mapping[str, object | None],
    ) -> None:
        if self.message is None:
            msg = "stop_insufficient_evidence requires message"
            raise ValueError(msg)
        _reject_unexpected(self.action, tool_values, allowed=set())
        _reject_unexpected(self.action, record_values, allowed=set())
        _reject_unexpected(self.action, finish_values, allowed=set())
        _reject_unexpected(self.action, terminal_values, allowed={"message"})
