"""Strict model-output schemas for Gemini structured responses."""

from __future__ import annotations

from pathlib import PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ModelCitation(BaseModel):
    """A citation proposed by the model, before deterministic validation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    file_path: str = Field(min_length=1, max_length=1_024)
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)

    @field_validator("file_path")
    @classmethod
    def validate_file_path(cls, value: str) -> str:
        if any(ord(character) < 32 or ord(character) == 127 for character in value):
            raise ValueError("file_path must not contain control characters")
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("file_path must be a repository-relative path")
        return value

    @model_validator(mode="after")
    def validate_range(self) -> ModelCitation:
        if self.line_end < self.line_start:
            raise ValueError("line_end must be greater than or equal to line_start")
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
            (ord(character) < 32 and character not in {"\n", "\t"})
            or ord(character) == 127
            for character in value
        ):
            raise ValueError("response text must not contain unsafe control characters")
        return value

    @model_validator(mode="after")
    def validate_grounding_shape(self) -> ModelGroundedResponse:
        if self.grounded and not self.citations:
            raise ValueError("grounded responses require at least one citation")
        if not self.grounded and self.citations:
            raise ValueError("ungrounded responses must not include citations")
        if not self.grounded and not self.refusal_reason:
            raise ValueError("ungrounded responses require a refusal_reason")
        return self
