"""Issue normalization with explicit size and control-character limits."""

from __future__ import annotations

from verirepo.errors import InputValidationError
from verirepo.repair.contracts import IssueInput

_CONTROL_CHAR_FLOOR = 32
_DELETE_CHAR_CODEPOINT = 127


def normalize_issue(text: str, *, max_chars: int, source: str = "cli") -> IssueInput:
    """Normalize one issue body without inventing absent issue fields."""

    normalized = text.strip()
    if not normalized:
        msg = "Issue text must not be empty."
        raise InputValidationError(msg)
    if len(normalized) > max_chars:
        msg = f"Issue text exceeds the configured {max_chars:,}-character limit."
        raise InputValidationError(msg)
    if any(
        (ord(character) < _CONTROL_CHAR_FLOOR and character not in {"\n", "\t"})
        or ord(character) == _DELETE_CHAR_CODEPOINT
        for character in normalized
    ):
        msg = "Issue text contains unsafe control characters."
        raise InputValidationError(msg)
    return IssueInput(body=normalized, source=source)
