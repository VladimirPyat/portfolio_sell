"""Category / family + Jaccard tag ranking → aggregate bands only."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any

from analogs.index import AnalogRow, AnalogsIndex


@dataclass(frozen=True)
class AnalogLookupResult:
    n_similar: int
    median_budget_max: float | None
    median_days_max: float | None
    responses_total: int
    confidence: str

    def to_dict(self) -> dict[str, object]:
        return {
            "n_similar": self.n_similar,
            "median_budget_max": self.median_budget_max,
            "median_days_max": self.median_days_max,
            "responses_total": self.responses_total,
            "confidence": self.confidence,
        }


def lookup(
    index: AnalogsIndex,
    *,
    category: str,
    family: str,
    tags: Sequence[str],
    cfg: Mapping[str, Any],
) -> AnalogLookupResult:
    """Same category, else family (if enabled); Jaccard rank; top-K aggregates."""
    top_k = int(cfg.get("top_k") or 15)
    family_fallback = bool(cfg.get("family_fallback", True))
    conf_raw = cfg.get("confidence") or {}
    conf_cfg: Mapping[str, Any] = conf_raw if isinstance(conf_raw, Mapping) else {}
    high_sim = int(conf_cfg.get("high_similar", 8) or 8)
    high_resp = int(conf_cfg.get("high_responses", 50) or 50)
    med_sim = int(conf_cfg.get("medium_similar", 3) or 3)
    def _usable(row: AnalogRow) -> bool:
        return row.budget_max is not None and row.timeline_max_days is not None

    pool = [r for r in index.rows if r.category == category and _usable(r)]
    if not pool and family_fallback and family:
        pool = [r for r in index.rows if r.family == family and _usable(r)]

    if not pool:
        return AnalogLookupResult(
            n_similar=0,
            median_budget_max=None,
            median_days_max=None,
            responses_total=0,
            confidence="low",
        )

    query = set(tags)
    ranked: list[tuple[float, AnalogRow]] = []
    for row in pool:
        score = _jaccard(query, set(row.tags))
        ranked.append((score, row))
    ranked.sort(key=lambda x: (-x[0], -x[1].responses, x[1].id))
    top = [r for _, r in ranked[:top_k]]

    budgets = [float(r.budget_max) for r in top if r.budget_max is not None]
    days = [float(r.timeline_max_days) for r in top if r.timeline_max_days is not None]
    responses_total = sum(r.responses for r in top)
    n = len(top)
    if n >= high_sim and responses_total >= high_resp:
        confidence = "high"
    elif n >= med_sim:
        confidence = "medium"
    else:
        confidence = "low"

    return AnalogLookupResult(
        n_similar=n,
        median_budget_max=float(median(budgets)) if budgets else None,
        median_days_max=float(median(days)) if days else None,
        responses_total=responses_total,
        confidence=confidence,
    )


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0
