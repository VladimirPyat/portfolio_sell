"""Словарь тегов для классификатора и простая стемминг-токенизация (без внешних NLP)."""

from __future__ import annotations

import re
from collections.abc import Iterable

from kb.schemas import Entry

STEM_PREFIX = 5
_TOKEN = re.compile(r"\w{3,}")
# Frequent function words that would otherwise give every entry a keyword hit.
_STOP_WORDS = frozenset(
    {
        "что", "как", "это", "эта", "этот", "эти", "где", "для", "или", "если", "так",
        "все", "вас", "вам", "ваш", "ваша", "ваше", "ваши", "мне", "меня", "мой", "моя",
        "мое", "мои", "нас", "нам", "наш", "наша", "наше", "наши", "при", "про", "без",
        "над", "под", "его", "она", "они", "оно", "был", "была", "были", "будет", "есть",
        "нет", "чем", "чтобы", "когда", "какой", "какая", "какое", "какие", "какую",
        "каких", "который", "которая", "которые", "тоже", "также", "уже", "еще", "только",
        "очень", "просто", "вот", "тут", "там", "кто", "чего", "можно", "нужно", "the",
        "and", "for", "you",
    }
)


def stems(text: str) -> frozenset[str]:
    """Lowercase, `ё→е`, tokens of ≥3 word chars, stop words dropped, 5-char prefixes."""
    lowered = text.lower().replace("ё", "е")
    return frozenset(
        tok[:STEM_PREFIX] for tok in _TOKEN.findall(lowered) if tok not in _STOP_WORDS
    )


def build_vocabulary(entries: Iterable[Entry], case_slugs: Iterable[str]) -> tuple[str, ...]:
    """Sorted unique tags + topics + case slugs."""
    vocab: set[str] = set(case_slugs)
    for entry in entries:
        vocab.update(entry.tags)
        vocab.add(entry.topic)
    return tuple(sorted(vocab))
