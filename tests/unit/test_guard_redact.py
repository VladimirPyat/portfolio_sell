"""Unit tests for PD redaction — shared vectors with widget."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from guard.redact import PLACEHOLDERS, redact_text

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "pd_vectors.json"


def _vectors() -> list[dict[str, str]]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", _vectors(), ids=lambda c: c["id"])
def test_pd_vector(case: dict[str, str]) -> None:
    result = redact_text(case["input"])
    assert result.text_redacted == case["expected"]


def test_placeholders_frozen() -> None:
    assert PLACEHOLDERS["PHONE"] == "[PHONE_REDACTED]"
    assert PLACEHOLDERS["EMAIL"] == "[EMAIL_REDACTED]"
    assert PLACEHOLDERS["TELEGRAM"] == "[TELEGRAM_REDACTED]"
    assert PLACEHOLDERS["NUMERIC_ID"] == "[NUMERIC_ID_REDACTED]"


def test_redaction_counts() -> None:
    result = redact_text("a@b.co and a@b.co")
    # two emails
    types = {r.type: r.count for r in result.redactions}
    assert types.get("EMAIL") == 2
