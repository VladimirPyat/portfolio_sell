"""Проверка размера сообщения до учёта в лимите."""

from __future__ import annotations

from typing import Literal

SizeError = Literal["empty", "too_long"]


def check_size(text: str, max_chars: int) -> SizeError | None:
    """`empty` — пусто после trim; `too_long` — длиннее `max_chars` после trim."""
    trimmed = text.strip()
    if not trimmed:
        return "empty"
    if len(trimmed) > max_chars:
        return "too_long"
    return None
