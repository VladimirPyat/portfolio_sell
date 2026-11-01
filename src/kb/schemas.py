"""Модель записи базы знаний (kb.md §Entry model)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

EntryKind = Literal["faq", "objection", "case", "site"]


@dataclass(frozen=True)
class Entry:
    """Одна запись KB: вопрос FAQ / возражение / раздел кейса / страница сайта."""

    id: str
    source_file: str
    kind: EntryKind
    topic: str
    site: bool
    tags: tuple[str, ...]
    case: str | None
    related: tuple[str, ...]
    links: tuple[str, ...]
    question: str
    answer: str
    title: str = ""
    nda: bool = False


@dataclass(frozen=True)
class CaseInfo:
    """Поля кейса из front matter, нужные ассистенту (tech_public / nda)."""

    slug: str
    title: str
    tech_public: tuple[str, ...]
    nda: bool


@dataclass(frozen=True)
class SiteLink:
    title: str
    path: str


@dataclass(frozen=True)
class Retrieval:
    """Результат поиска: записи, их id, разрешённые ссылки и контекст для LLM."""

    entries: tuple[Entry, ...]
    ids: tuple[str, ...]
    links: tuple[str, ...]
    context_text: str

    @property
    def empty(self) -> bool:
        return not self.entries
