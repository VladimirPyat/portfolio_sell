"""Personal-data redaction — placeholders must match widget JS."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Placeholder format frozen in contracts/guard.md
PLACEHOLDERS = {
    "PHONE": "[PHONE_REDACTED]",
    "EMAIL": "[EMAIL_REDACTED]",
    "TELEGRAM": "[TELEGRAM_REDACTED]",
    "NUMERIC_ID": "[NUMERIC_ID_REDACTED]",
}

# Order matters: EMAIL before PHONE-ish; TELEGRAM before generic @; long IDs last.
_EMAIL = re.compile(
    r"(?i)\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b"
)
_TELEGRAM_URL = re.compile(
    r"(?i)\b(?:https?://)?t\.me/[a-z0-9_]{5,32}\b"
)
_TELEGRAM_AT = re.compile(
    r"(?<![a-zA-Z0-9_])@[a-zA-Z][a-zA-Z0-9_]{4,31}\b"
)
# Phone-like only: +intl, RU 7/8 (compact or with separators). Plain digit IDs → NUMERIC_ID.
_PHONE = re.compile(
    r"(?<!\d)("
    r"\+\d[\d\-\s()]{8,16}\d"  # international with leading +
    r"|(?:8|\+?7)[\s\-\(]*\d{3}[\s\-\)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}"  # RU formatted
    r"|(?:8|\+?7)\d{10}"  # RU compact 11 digits
    r")(?!\d)"
)
# Long digit runs (ids); threshold 10 — years/prices stay in vectors
_NUMERIC_ID = re.compile(r"(?<!\d)\d{10,}(?!\d)")


@dataclass
class RedactionHit:
    type: str
    count: int


@dataclass
class RedactionResult:
    text_redacted: str
    redactions: list[RedactionHit] = field(default_factory=list)


def _apply(
    text: str,
    pattern: re.Pattern[str],
    pd_type: str,
    counts: dict[str, int],
) -> str:
    placeholder = PLACEHOLDERS[pd_type]

    def _sub(match: re.Match[str]) -> str:
        counts[pd_type] = counts.get(pd_type, 0) + 1
        return placeholder

    return pattern.sub(_sub, text)


def redact_text(text: str) -> RedactionResult:
    """Redact PHONE, EMAIL, TELEGRAM/@username, NUMERIC_ID in order."""
    if text is None:
        raise TypeError("text must be a string")
    counts: dict[str, int] = {}
    out = text
    out = _apply(out, _EMAIL, "EMAIL", counts)
    out = _apply(out, _TELEGRAM_URL, "TELEGRAM", counts)
    out = _apply(out, _TELEGRAM_AT, "TELEGRAM", counts)
    out = _apply(out, _PHONE, "PHONE", counts)
    out = _apply(out, _NUMERIC_ID, "NUMERIC_ID", counts)
    redactions = [RedactionHit(type=k, count=v) for k, v in sorted(counts.items())]
    return RedactionResult(text_redacted=out, redactions=redactions)
