"""Small deterministic tokenizer for repository paths, symbols, and source text."""

from __future__ import annotations

import re

_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "the",
        "this",
        "to",
        "what",
        "where",
        "which",
        "with",
    }
)


def tokenize(value: str, *, remove_stop_words: bool = False) -> tuple[str, ...]:
    """Return stable lowercase tokens with camelCase and snake_case separation."""

    expanded = _CAMEL_BOUNDARY.sub(" ", value.replace("_", " ").replace("-", " "))
    tokens = tuple(match.group(0).casefold() for match in _TOKEN_RE.finditer(expanded))
    if not remove_stop_words:
        return tokens
    return tuple(token for token in tokens if token not in _STOP_WORDS and len(token) > 1)
