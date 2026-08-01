"""Consistent logging configuration with basic secret redaction."""

from __future__ import annotations

import logging
import re
from typing import Final

_AUTHORIZATION_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?i)\bauthorization\s*[:=]\s*(?:bearer\s+)?[^\s,;]+"
)
_SECRET_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?i)\b(api[_-]?key|token|password|credential)\s*[:=]\s*[^\s,;]+"
)


class SecretRedactionFilter(logging.Filter):
    """Redact common credential-like values from formatted log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        redacted = _AUTHORIZATION_PATTERN.sub("authorization=<redacted>", message)
        redacted = _SECRET_PATTERN.sub(r"\1=<redacted>", redacted)
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


def configure_logging(*, verbose: bool = False) -> None:
    """Configure stderr logging once for the current process."""

    level = logging.DEBUG if verbose else logging.INFO
    handler = logging.StreamHandler()
    handler.addFilter(SecretRedactionFilter())
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s event=%(message)s")
    )
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level)
    root.addHandler(handler)
