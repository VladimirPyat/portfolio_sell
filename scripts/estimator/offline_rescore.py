#!/usr/bin/env python3
"""Offline rescore of a stored eval runs.jsonl with current catalog/rates + normalize.

No LLM calls. Reconstructs items from scored estimate blocks (reasons ≈ stored adds),
applies normalize_work_items, then pricing.score. Prints band share vs budget_max /
timeline_max_days (run_no=1 only, same as eval band table).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from estimator.config import load_estimator_config  # noqa: E402
from estimator.normalize_items import normalize_work_items  # noqa: E402
from estimator.schemas import WorkItem  # noqa: E402
from pricing.score import score  # noqa: E402


def _band(ratio: float) -> str:
    if ratio < 0.5:
        return "below"
    if ratio <= 1.1:
        return "in"
    return "above"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--runs",
        type=Path,
        default=ROOT / "data/eval/results/estimator/20261102T211738Z/runs.jsonl",
    )
    ap.add_argument("--run-no", type=int, default=1, help="Which replicate to score")
    ap.add_argument(
        "--min-budget",
        type=float,
        default=30000.0,
        help="Exclude micro-budgets below project floor (default 30000)",
    )
    args = ap.parse_args()

    cfg = load_estimator_config(ROOT / "config")
    rates = cfg.rates.model_dump()
    catalog_by_key = {k: v.model_dump() for k, v in cfg.catalog_by_key.items()}

    price_rows: list[tuple[str, float, float, float]] = []
    days_rows: list[tuple[str, float, float, float]] = []
    norm_note_counts: dict[str, int] = defaultdict(int)

    with args.runs.open(encoding="utf-8") as fh:
        for line in fh:
            row = json.loads(line)
            if int(row.get("run_no") or 0) != args.run_no:
                continue
            result = row.get("result") or {}
            if result.get("status") != "estimated":
                continue
            est = result.get("estimate") or {}
            derived = (result.get("profile") or {}).get("derived") or {}
            blocks = result.get("blocks") or []
            budget = row.get("budget_max")
            days_max = row.get("timeline_max_days")
            category = str(row.get("category") or "unknown")
            if budget is not None and float(budget) < args.min_budget:
                continue

            raw_items: list[WorkItem] = []
            for b in est.get("blocks") or []:
                kind = b.get("kind")
                for it in b.get("items") or []:
                    raw_items.append(
                        WorkItem(
                            block_kind=str(kind),
                            key=str(it["key"]),
                            volume=it.get("volume"),
                            volume_source="stated",
                            reasons=list(it.get("adds") or []),
                            evidence=None,
                        )
                    )

            normalized, notes = normalize_work_items(
                raw_items,
                interface_final=derived.get("interface_final"),
                latency_tier=derived.get("latency_tier"),
                retrieval_size=derived.get("retrieval_size"),
            )
            for n in notes:
                prefix = n.split(":")[0]
                norm_note_counts[prefix] += 1

            item_dicts = [
                {
                    "key": w.key,
                    "block_kind": w.block_kind,
                    "volume": w.volume,
                    "reasons": w.reasons,
                }
                for w in normalized
            ]
            scored = score(
                derived,
                blocks,
                item_dicts,
                rates,
                catalog_by_key,
                assumptions=est.get("assumptions") or [],
            )

            if budget and float(budget) > 0 and scored.price_mid_raw is not None:
                ratio = float(scored.price_mid_raw) / float(budget)
                price_rows.append((category, ratio, float(budget), scored.price_mid_raw))
            if days_max and float(days_max) > 0:
                days_mid = (scored.days[0] + scored.days[1]) / 2.0
                ratio_d = days_mid / float(days_max)
                days_rows.append((category, ratio_d, float(days_max), days_mid))

    def summarize(rows: list[tuple[str, float, float, float]], label: str) -> None:
        if not rows:
            print(f"{label}: n=0")
            return
        ratios = [r[1] for r in rows]
        ratios_sorted = sorted(ratios)
        mid = ratios_sorted[len(ratios_sorted) // 2]
        counts = {"in": 0, "below": 0, "above": 0}
        by_cat: dict[str, list[float]] = defaultdict(list)
        for cat, ratio, _, _ in rows:
            counts[_band(ratio)] += 1
            by_cat[cat].append(ratio)
        print(
            f"{label}: n={len(rows)} in={counts['in']} below={counts['below']} "
            f"above={counts['above']} median={mid:.3f}"
        )
        print(f"  share_in={counts['in'] / len(rows):.1%}")
        print("  by category (median ratio):")
        for cat in sorted(by_cat):
            vals = sorted(by_cat[cat])
            m = vals[len(vals) // 2]
            print(f"    {cat}: {m:.3f} (n={len(vals)})")

    print(f"runs={args.runs}")
    print(f"k_agent={rates['k_agent']} rate={rates['rate']} catalog_items={len(catalog_by_key)}")
    print(f"normalize note prefixes: {dict(sorted(norm_note_counts.items()))}")
    summarize(price_rows, "price")
    summarize(days_rows, "days")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
