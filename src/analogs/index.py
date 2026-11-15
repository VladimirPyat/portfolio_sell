"""Load analog index JSONL (no free-text fields)."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnalogRow:
    id: str
    ai_scope: str
    category: str
    family: str
    tags: tuple[str, ...]
    budget_max: float | None
    timeline_max_days: float | None
    responses: int


@dataclass
class AnalogsIndex:
    rows: list[AnalogRow] = field(default_factory=list)
    missing: bool = False

    def __len__(self) -> int:
        return len(self.rows)


def load_index(path: Path) -> AnalogsIndex:
    """Load index.jsonl; missing file → empty index + warning (estimate still works)."""
    if not path.is_file():
        log.warning("analogs_index_missing path=%s", path)
        return AnalogsIndex(rows=[], missing=True)
    rows: list[AnalogRow] = []
    with path.open(encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                data: dict[str, Any] = json.loads(line)
                budget = data.get("budget_max")
                days = data.get("timeline_max_days")
                rows.append(
                    AnalogRow(
                        id=str(data["id"]),
                        ai_scope=str(data.get("ai_scope") or ""),
                        category=str(data.get("category") or ""),
                        family=str(data.get("family") or ""),
                        tags=tuple(str(t) for t in (data.get("tags") or [])),
                        budget_max=float(budget) if budget is not None else None,
                        timeline_max_days=float(days) if days is not None else None,
                        responses=int(data.get("responses") or 0),
                    )
                )
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                log.warning("analogs_index_skip line=%s", line_no)
                continue
    return AnalogsIndex(rows=rows, missing=False)
