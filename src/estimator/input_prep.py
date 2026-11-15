"""Prepare redacted ТЗ (+ clarification answers) for estimator LLM steps (EST-001)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from guard.caps import check_size
from guard.redact import redact_text

PrepareError = Literal[
    "empty",
    "too_long",
    "too_many_answers",
    "answer_too_long",
    "empty_answer",
]


@dataclass(frozen=True)
class PreparedEstimateInput:
    """Redacted blob ready for LLM; never contains raw answer_text."""

    text: str
    n_answers: int


def prepare_estimate_input(
    tz_text: str,
    answers: Sequence[dict[str, str]] | None,
    *,
    max_tz_chars: int,
    max_answers: int,
    max_answer_chars: int,
) -> PreparedEstimateInput | PrepareError:
    """Redact TZ and each answer independently, then join with safe delimiters.

    Caps are validated before redaction join. Oversize → explicit error codes
    (never silent truncate of PD into the prompt).
    """
    size_err = check_size(tz_text, max_tz_chars)
    if size_err is not None:
        return size_err

    redacted_tz = redact_text(tz_text).text_redacted
    if not answers:
        return PreparedEstimateInput(text=redacted_tz, n_answers=0)

    if len(answers) > max_answers:
        return "too_many_answers"

    lines: list[str] = [redacted_tz, "", "<answers>"]
    for a in answers:
        raw = a.get("answer_text") or ""
        key = (a.get("question_key") or "").strip() or "?"
        ans_err = check_size(raw, max_answer_chars)
        if ans_err == "empty":
            return "empty_answer"
        if ans_err == "too_long":
            return "answer_too_long"
        redacted_ans = redact_text(raw).text_redacted
        lines.append(f"- {key}: {redacted_ans}")
    lines.append("</answers>")
    return PreparedEstimateInput(text="\n".join(lines), n_answers=len(answers))
