from __future__ import annotations

import pytest

from verirepo.errors import InputValidationError
from verirepo.repository.url import validate_repository_url


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://github.com/owner/repo", "https://github.com/owner/repo.git"),
        ("https://github.com/owner/repo.git", "https://github.com/owner/repo.git"),
        ("https://github.com:443/owner/repo", "https://github.com/owner/repo.git"),
        ("https://github.com/a/r", "https://github.com/a/r.git"),
    ],
)
def test_accepts_canonical_public_github_urls(value: str, expected: str) -> None:
    result = validate_repository_url(value)
    assert result.clone_url == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        " https://github.com/owner/repo",
        "https://github.com/owner/repo ",
        "http://github.com/owner/repo",
        "ssh://github.com/owner/repo",
        "git@github.com:owner/repo.git",
        "https://evil.example/owner/repo",
        "https://github.com.evil.example/owner/repo",
        "https://user@github.com/owner/repo",
        "https://user:password@github.com/owner/repo",
        "https://github.com:444/owner/repo",
        "https://github.com/owner/repo?x=1",
        "https://github.com/owner/repo#readme",
        "https://github.com/owner/repo/extra",
        "https://github.com/owner/repo/",
        "https://github.com/owner%2Frepo/project",
        "https://github.com/-owner/repo",
        "https://github.com/owner-/repo",
        "https://github.com/owner/.repo",
        "https://github.com/owner/repo.",
        "https://github.com/owner/repo\n",
        "https://[github.com/owner/repo",
    ],
)
def test_rejects_noncanonical_or_unsafe_urls(value: str) -> None:
    with pytest.raises(InputValidationError):
        validate_repository_url(value)
