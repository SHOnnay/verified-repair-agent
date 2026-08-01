"""Strict model-output schemas for Gemini structured responses."""

from __future__ import annotations

from pathlib import PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_CONTROL_CHAR_FLOOR = 32
_DELETE_CHAR_CODEPOINT = 127


class ModelCitation(BaseModel):
    """A citation proposed by the model, before deterministic validation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    file_path: str = Field(min_length=1, max_length=1_024)
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)

    @field_validator("file_path")
    @classmethod
    def validate_file_path(cls, value: str) -> str:
        if any(
            ord(character) < _CONTROL_CHAR_FLOOR or ord(character) == _DELETE_CHAR_CODEPOINT
            for character in value
        ):
            msg = "file_path must not contain control characters"
            raise ValueError(msg)
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts:
            msg = "file_path must be a repository-relative path"
            raise ValueError(msg)
        return value

    @model_validator(mode="after")
    def validate_range(self) -> ModelCitation:
        if self.line_end < self.line_start:
            msg = "line_end must be greater than or equal to line_start"
            raise ValueError(msg)
        return self


class ModelGroundedResponse(BaseModel):
    """Exact JSON response contract requested from Gemini."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    answer_text: str = Field(min_length=1, max_length=16_000)
    citations: tuple[ModelCitation, ...] = Field(default_factory=tuple, max_length=20)
    grounded: bool
    refusal_reason: str | None = Field(default=None, max_length=2_000)

    @field_validator("answer_text", "refusal_reason")
    @classmethod
    def validate_text_controls(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(
            (ord(character) < _CONTROL_CHAR_FLOOR and character not in {"\n", "\t"})
            or ord(character) == _DELETE_CHAR_CODEPOINT
            for character in value
        ):
            msg = "response text must not contain unsafe control characters"
            raise ValueError(msg)
        return value

    @model_validator(mode="after")
    def validate_grounding_shape(self) -> ModelGroundedResponse:
        if self.grounded and not self.citations:
            msg = "grounded responses require at least one citation"
            raise ValueError(msg)
        if not self.grounded and self.citations:
            msg = "ungrounded responses must not include citations"
            raise ValueError(msg)
        if not self.grounded and not self.refusal_reason:
            msg = "ungrounded responses require a refusal_reason"
            raise ValueError(msg)
        return self
