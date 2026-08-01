"""Strict validation and normalization of public GitHub repository URLs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import SplitResult, urlsplit

from verirepo.errors import InputValidationError

_OWNER_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
_REPOSITORY_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,98}[A-Za-z0-9])?")
_CONTROL_CHAR_FLOOR = 32
_DELETE_CHAR_CODEPOINT = 127
_SEGMENT_COUNT = 3


@dataclass(frozen=True, slots=True)
class ValidatedRepositoryURL:
    """A normalized repository identity safe to pass as one subprocess argument."""

    owner: str
    repository: str
    clone_url: str
    display_url: str


def _reject_control_characters(value: str) -> None:
    if any(
        ord(character) < _CONTROL_CHAR_FLOOR or ord(character) == _DELETE_CHAR_CODEPOINT
        for character in value
    ):
        msg = "Repository URL must not contain control characters."
        raise InputValidationError(msg)


def _validated_port(parsed: SplitResult) -> int | None:
    try:
        return parsed.port
    except ValueError as exc:
        msg = "Repository URL contains an invalid port."
        raise InputValidationError(msg) from exc


def validate_repository_url(value: str) -> ValidatedRepositoryURL:  # noqa: PLR0912, PLR0915
    """Validate an exact public ``https://github.com/owner/repo`` URL.

    Parsing is intentionally strict. VeriRepo does not accept shorthand, SSH URLs,
    embedded credentials, query strings, fragments, extra path components, or
    alternate hosts that merely contain the text ``github.com``.
    """

    if not value:
        msg = "Repository URL is required."
        raise InputValidationError(msg)
    if value != value.strip():
        msg = "Repository URL must not contain leading or trailing whitespace."
        raise InputValidationError(msg)
    _reject_control_characters(value)

    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
    except ValueError as exc:
        msg = "Repository URL is malformed."
        raise InputValidationError(msg) from exc
    if parsed.scheme != "https":
        msg = "Repository URL scheme must be https."
        raise InputValidationError(msg)
    if hostname != "github.com":
        msg = "Repository URL host must be exactly github.com."
        raise InputValidationError(msg)
    if parsed.username is not None or parsed.password is not None:
        msg = "Repository URL must not contain embedded credentials."
        raise InputValidationError(msg)
    port = _validated_port(parsed)
    if port not in (None, 443):
        msg = "Repository URL may use only the default HTTPS port."
        raise InputValidationError(msg)
    expected_netloc = "github.com" if port is None else "github.com:443"
    if parsed.netloc != expected_netloc:
        msg = "Repository URL authority is not in an accepted canonical form."
        raise InputValidationError(msg)
    if parsed.query or parsed.fragment:
        msg = "Repository URL must not contain a query string or fragment."
        raise InputValidationError(msg)

    segments = parsed.path.split("/")
    if len(segments) != _SEGMENT_COUNT or segments[0] != "":
        msg = "Repository URL path must be exactly /<owner>/<repository>."
        raise InputValidationError(msg)
    owner, repository = segments[1], segments[2]
    if repository.endswith(".git"):
        repository = repository[:-4]
    if not owner or not repository:
        msg = "Repository owner and name are required."
        raise InputValidationError(msg)
    if _OWNER_RE.fullmatch(owner) is None:
        msg = "Repository owner contains unsupported characters or length."
        raise InputValidationError(msg)
    if _REPOSITORY_RE.fullmatch(repository) is None or repository in {".", ".."}:
        msg = "Repository name contains unsupported characters or length."
        raise InputValidationError(msg)

    display_url = f"https://github.com/{owner}/{repository}"
    return ValidatedRepositoryURL(
        owner=owner,
        repository=repository,
        clone_url=f"{display_url}.git",
        display_url=display_url,
    )
