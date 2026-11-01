"""База знаний ассистента: загрузка `content/` и подбор записей без векторов (kb.md)."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from kb.loader import KbLoadError, load_content
from kb.retrieve import RetrieveLimits, retrieve
from kb.schemas import CaseInfo, Entry, Retrieval, SiteLink
from kb.vocab import build_vocabulary, stems

__all__ = [
    "CaseInfo",
    "Entry",
    "KbLoadError",
    "KnowledgeBase",
    "Retrieval",
    "RetrieveLimits",
    "SiteLink",
]

DEFAULT_LIMITS = RetrieveLimits(max_entries=6, max_related=4, max_context_chars=8000)


class KnowledgeBase:
    """Загруженная KB (неизменяемая после старта; перезагрузка — рестарт процесса)."""

    def __init__(
        self,
        entries: tuple[Entry, ...],
        cases: dict[str, CaseInfo],
        site_map: tuple[SiteLink, ...],
        *,
        excluded: int = 0,
        warnings: int = 0,
        limits: RetrieveLimits = DEFAULT_LIMITS,
    ) -> None:
        self.entries = entries
        self.cases = cases
        self.site_map = site_map
        self.limits = limits
        self._excluded = excluded
        self._warnings = warnings
        self._by_id = {e.id: e for e in entries}
        self._stems = {
            e.id: stems(" ".join([e.question, *e.tags, e.title if e.kind == "case" else ""]))
            for e in entries
        }
        self._vocabulary = build_vocabulary(entries, cases)

    @classmethod
    def load(
        cls,
        content_dir: Path,
        lead_form_path: str,
        *,
        limits: RetrieveLimits = DEFAULT_LIMITS,
    ) -> KnowledgeBase:
        loaded = load_content(content_dir, lead_form_path)
        return cls(
            loaded.entries,
            loaded.cases,
            loaded.site_map,
            excluded=loaded.excluded,
            warnings=loaded.warnings,
            limits=limits,
        )

    def get(self, entry_id: str) -> Entry | None:
        return self._by_id.get(entry_id)

    def vocabulary(self) -> tuple[str, ...]:
        return self._vocabulary

    def case_slugs(self) -> tuple[str, ...]:
        return tuple(sorted(self.cases))

    def retrieve(
        self,
        query_text: str,
        tags: Iterable[str],
        case: str | None,
        kind: str | None,
    ) -> Retrieval:
        return retrieve(
            self.entries,
            self._stems,
            self.site_map,
            query_text=query_text,
            tags=tags,
            case=case,
            kind=kind,
            limits=self.limits,
        )

    def report(self) -> dict[str, int]:
        """Только счётчики — без текста записей."""
        counts = {"faq": 0, "objection": 0, "case": 0, "site": 0}
        for e in self.entries:
            counts[e.kind] += 1
        return {
            **counts,
            "excluded": self._excluded,
            "vocabulary": len(self._vocabulary),
            "warnings": self._warnings,
            "site_map": len(self.site_map),
        }
