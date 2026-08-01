"""Safe source-text loading with Python encoding-cookie support."""

from __future__ import annotations

import tokenize
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


class SourceReadError(ValueError):
    """Raised when an eligible text file cannot be decoded safely."""


def _sanitized_error(exc: BaseException, path: Path) -> str:
    message = str(exc)
    for raw_path in {str(path), path.as_posix(), repr(str(path))}:
        message = message.replace(raw_path, "<repository-file>")
    return f"{type(exc).__name__}: {message}"


def read_source_text(path: Path, *, language: str | None) -> str:
    """Read text strictly, using PEP 263-aware decoding for Python source."""

    try:
        if language == "python":
            with tokenize.open(path) as handle:
                return handle.read()
        return path.read_text(encoding="utf-8")
    except (OSError, SyntaxError, UnicodeDecodeError) as exc:
        raise SourceReadError(_sanitized_error(exc, path)) from exc
