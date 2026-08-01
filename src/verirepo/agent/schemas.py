"""Strict model decision schema for the bounded repository agent."""

from __future__ import annotations

import importlib
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

if TYPE_CHECKING:
    from verirepo.reasoning.schemas import ModelGroundedResponse
AgentAction = Literal[
    "inspect_structure",
    "search_code",
    "find_symbol",
    "read_file",
    "finish",
]
_CONTROL_CHAR_FLOOR = 32
_DELETE_CHAR_CODEPOINT = 127


class ModelAgentDecision(BaseModel):
    """One model-selected tool action or a final grounded response."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    action: AgentAction
    action_reason: str = Field(min_length=1, max_length=500)
    query: str | None = Field(default=None, max_length=4_000)
    limit: int | None = Field(default=None, ge=1, le=10)
    file_path: str | None = Field(default=None, max_length=1_024)
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    final: ModelGroundedResponse | None = None

    @field_validator("action_reason", "query")
    @classmethod
    def validate_text_controls(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(
            (ord(character) < _CONTROL_CHAR_FLOOR and character not in {"\n", "\t"})
            or ord(character) == _DELETE_CHAR_CODEPOINT
            for character in value
        ):
            msg = "agent text must not contain unsafe control characters"
            raise ValueError(msg)
        return value

    @field_validator("file_path")
    @classmethod
    def validate_file_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(
            ord(character) < _CONTROL_CHAR_FLOOR or ord(character) == _DELETE_CHAR_CODEPOINT
            for character in value
        ):
            msg = "file_path must not contain control characters"
            raise ValueError(msg)
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts or str(path) != value:
            msg = "file_path must be normalized and repository-relative"
            raise ValueError(msg)
        return value

    @model_validator(mode="after")
    def validate_action_arguments(self) -> ModelAgentDecision:
        if self.action in {"search_code", "find_symbol"}:
            if not self.query or not self.query.strip():
                msg = f"{self.action} requires query"
                raise ValueError(msg)
            if any(
                value is not None
                for value in (self.file_path, self.line_start, self.line_end, self.final)
            ):
                msg = f"{self.action} received incompatible fields"
                raise ValueError(msg)
        elif self.action == "read_file":
            if self.file_path is None or self.line_start is None or self.line_end is None:
                msg = "read_file requires file_path, line_start, and line_end"
                raise ValueError(msg)
            if self.line_end < self.line_start:
                msg = "line_end must be greater than or equal to line_start"
                raise ValueError(msg)
            if any(value is not None for value in (self.query, self.limit, self.final)):
                msg = "read_file received incompatible fields"
                raise ValueError(msg)
        elif self.action == "inspect_structure":
            if any(
                value is not None
                for value in (
                    self.query,
                    self.file_path,
                    self.line_start,
                    self.line_end,
                    self.final,
                )
            ):
                msg = "inspect_structure received incompatible fields"
                raise ValueError(msg)
        elif self.action == "finish":
            if self.final is None:
                msg = "finish requires final"
                raise ValueError(msg)
            if any(
                value is not None
                for value in (
                    self.query,
                    self.limit,
                    self.file_path,
                    self.line_start,
                    self.line_end,
                )
            ):
                msg = "finish received incompatible tool fields"
                raise ValueError(msg)
        return self


ModelAgentDecision.model_rebuild(
    _types_namespace={
        "ModelGroundedResponse": importlib.import_module(
            "verirepo.reasoning.schemas"
        ).ModelGroundedResponse,
    }
)
