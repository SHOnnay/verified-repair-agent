from __future__ import annotations

import pytest

from verirepo.errors import InputValidationError
from verirepo.repair.issue_intake import normalize_issue


def test_normalize_issue_strips_and_preserves_source() -> None:
    result = normalize_issue("  broken validation  ", max_chars=100, source="file")
    assert result.body == "broken validation"
    assert result.source == "file"


@pytest.mark.parametrize("value", ["", "   "])
def test_normalize_issue_rejects_empty(value: str) -> None:
    with pytest.raises(InputValidationError):
        normalize_issue(value, max_chars=100)


def test_normalize_issue_rejects_control_character() -> None:
    with pytest.raises(InputValidationError):
        normalize_issue("bad\x00issue", max_chars=100)
