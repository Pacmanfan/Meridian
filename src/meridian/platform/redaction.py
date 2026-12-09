"""Keep credentials, tokens and account identifiers out of every output.

A process-wide :data:`REDACTOR` learns each secret value when it is loaded and
replaces it wherever it would be printed, logged or put in an error message.
Pattern rules also mask OAuth parameters and authorization headers whose values
were never registered (MER-ACQ-009).
"""

from __future__ import annotations

import logging
import re
import threading

MASK = "[REDACTED]"

_PATTERNS = (
    # OAuth parameters in headers, query strings and form bodies.
    # oauth_problem and the protocol constants stay readable: they carry no secret.
    (re.compile(r"(oauth_(?!problem\b|signature_method\b|version\b|callback_confirmed\b)[a-z_]+)=(\"?)[^\",&\s]+"),
     r"\1=\2" + MASK),
    # The authorize page carries the consumer key and request token as key= and token=.
    (re.compile(r"([?&](?:key|token)=)[^&\s]+"), r"\1" + MASK),
    # Whole authorization headers.
    (re.compile(r"(Authorization:\s*)\S.*", re.IGNORECASE), r"\1" + MASK),
    (re.compile(r"(OAuth\s+realm=)\S.*"), r"\1" + MASK),
)

# Shorter values are too likely to occur by chance to be replaced everywhere.
_MIN_LENGTH = 6


class Redactor:
    def __init__(self) -> None:
        self._values: set[str] = set()
        self._lock = threading.Lock()

    def register(self, value: str | None) -> None:
        if value and len(value) >= _MIN_LENGTH:
            with self._lock:
                self._values.add(value)

    def redact(self, text: object) -> str:
        result = str(text)
        with self._lock:
            values = sorted(self._values, key=len, reverse=True)
        for value in values:
            if value in result:
                result = result.replace(value, MASK)
        for pattern, replacement in _PATTERNS:
            result = pattern.sub(replacement, result)
        return result


REDACTOR = Redactor()


def mask_identifier(value: str | None, keep: int = 4) -> str:
    """Show only the last ``keep`` characters, e.g. ``****1234``."""
    if not value:
        return ""
    tail = value[-keep:] if len(value) > keep else ""
    return "****" + tail


class RedactingFilter(logging.Filter):
    """Logging filter that rewrites each record's message through the redactor."""

    def __init__(self, redactor: Redactor = REDACTOR) -> None:
        super().__init__()
        self._redactor = redactor

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = self._redactor.redact(record.getMessage())
        record.args = ()
        if record.exc_info:
            # Render the traceback now, redacted, so the handler cannot print it raw.
            formatter = logging.Formatter()
            record.exc_text = self._redactor.redact(formatter.formatException(record.exc_info))
            record.exc_info = None
        return True


def install_log_redaction(logger: logging.Logger | None = None) -> None:
    """Attach the redacting filter to every handler of ``logger`` (root by default)."""
    target = logger or logging.getLogger()
    for handler in target.handlers:
        if not any(isinstance(f, RedactingFilter) for f in handler.filters):
            handler.addFilter(RedactingFilter())
