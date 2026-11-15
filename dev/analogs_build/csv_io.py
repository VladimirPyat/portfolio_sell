"""Read fl.ru-style CSV rows (bids: max only)."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CsvProject:
    project_id: str
    url: str
    title: str
    description: str
    budget_max: float | None
    timeline_max_days: float | None
    responses_count: int | None


def _parse_float(raw: str | None) -> float | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        return float(text.replace(" ", "").replace("\u00a0", ""))
    except ValueError:
        return None


def _parse_int(raw: str | None) -> int | None:
    val = _parse_float(raw)
    if val is None:
        return None
    return int(val)


def read_projects(csv_path: Path) -> list[CsvProject]:
    rows: list[CsvProject] = []
    with csv_path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for raw in reader:
            pid = str(raw.get("project_id") or "").strip()
            if not pid:
                continue
            rows.append(
                CsvProject(
                    project_id=pid,
                    url=str(raw.get("url") or ""),
                    title=str(raw.get("title") or ""),
                    description=str(raw.get("description_clean") or ""),
                    budget_max=_parse_float(raw.get("budget_max")),
                    timeline_max_days=_parse_float(raw.get("timeline_max_days")),
                    responses_count=_parse_int(raw.get("responses_count")),
                )
            )
    return rows


def project_to_meta(row: CsvProject) -> dict[str, Any]:
    return {
        "project_id": row.project_id,
        "url": row.url,
        "title": row.title,
        "budget_max": row.budget_max,
        "timeline_max_days": row.timeline_max_days,
        "responses_count": row.responses_count,
    }
