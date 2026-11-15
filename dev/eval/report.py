"""Aggregate eval report (sample_id only — no titles / descriptions)."""

from __future__ import annotations

import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from estimator.config import EstimatorConfig

CODE_OVERHEAD = frozenset({"quality", "pd_measures", "deployment"})
BAND = (0.5, 1.1)
# Micro freelance bids below our project floor are out of scope for band share (D-034 / min price).
DEFAULT_MIN_BAND_BUDGET = 30_000.0


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.is_file():
        return rows
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _derived_keys(profile: dict[str, Any] | None) -> dict[str, str] | None:
    if not profile:
        return None
    facts = profile.get("facts") or {}
    derived = profile.get("derived") or {}
    tt = facts.get("task_types") or {}
    corpus = (facts.get("corpus_size") or {}).get("value")
    if corpus is None:
        for a in profile.get("assumptions") or []:
            if a.get("field") == "corpus_size":
                corpus = a.get("value_used")
                break
    ai_scope = (facts.get("ai_scope") or {}).get("value")
    if ai_scope is None:
        for a in profile.get("assumptions") or []:
            if a.get("field") == "ai_scope":
                ai_scope = a.get("value_used")
                break
    return {
        "ai_scope": str(ai_scope or ""),
        "primary": str(tt.get("primary") or ""),
        "pd_level": str(derived.get("pd_level") or ""),
        "deployment": str(derived.get("deployment") or ""),
        "accuracy_tier": str(derived.get("accuracy_tier") or ""),
        "latency_tier": str(derived.get("latency_tier") or ""),
        "interface_final": str(derived.get("interface_final") or ""),
        "corpus_size": str(corpus or ""),
    }


def _hours_span_ok(est: dict[str, Any]) -> bool | None:
    th = est.get("total_h") or [0, 0]
    lo, hi = float(th[0]), float(th[1])
    if lo <= 0:
        return None
    return (hi / lo) <= 1.25


def _family_hours(est: dict[str, Any]) -> dict[str, float]:
    out: dict[str, float] = defaultdict(float)
    for block in est.get("blocks") or []:
        kind = str(block.get("kind") or "")
        hrs = block.get("hours") or [0, 0]
        mid = (float(hrs[0]) + float(hrs[1])) / 2.0
        family = "overhead" if kind in CODE_OVERHEAD else kind
        out[family] += mid
    return dict(out)


def build_report(
    *,
    run_dir: Path,
    cfg: EstimatorConfig,
    frozen_path: Path | None = None,
    min_band_budget: float | None = None,
) -> tuple[dict[str, Any], str]:
    runs = _load_jsonl(run_dir / "runs.jsonl")
    frozen_labels: dict[int, dict[str, str]] = {}
    if frozen_path and frozen_path.is_file():
        for row in _load_jsonl(frozen_path):
            frozen_labels[int(row["sample_id"])] = dict(row.get("labels") or {})

    rates_preview = cfg.rates_dict() if hasattr(cfg, "rates_dict") else {}
    band_floor = float(
        min_band_budget
        if min_band_budget is not None
        else rates_preview.get("min_project_price") or DEFAULT_MIN_BAND_BUDGET
    )

    by_sample: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in runs:
        if "result" not in row:
            continue
        by_sample[int(row["sample_id"])].append(row)

    key_fields = [
        "ai_scope",
        "primary",
        "pd_level",
        "deployment",
        "accuracy_tier",
        "latency_tier",
        "interface_final",
        "corpus_size",
    ]
    field_correct: Counter[str] = Counter()
    field_total: Counter[str] = Counter()
    primary_confusion: dict[str, Counter[str]] = defaultdict(Counter)
    pd_miss_ids: list[int] = []
    fp_rich: list[int] = []
    fp_gpu: list[int] = []

    identical_profile = 0
    hours_ok = 0
    same_blocks = 0
    stability_n = 0

    ratios_price: list[float] = []
    ratios_days: list[float] = []
    price_in = price_below = price_above = 0
    days_in = days_below = days_above = 0
    by_cat_price: dict[str, list[float]] = defaultdict(list)
    by_family_share: dict[str, list[float]] = defaultdict(list)

    q_counts: list[int] = []
    q_keys: Counter[str] = Counter()
    step_tokens: Counter[str] = Counter()
    step_ms: Counter[str] = Counter()
    step_n: Counter[str] = Counter()
    provider_errors = 0

    for sid, rows in sorted(by_sample.items()):
        rows = sorted(rows, key=lambda r: int(r.get("run_no") or 0))
        # profile quality vs frozen (use run 1)
        r0 = rows[0]
        result0 = r0.get("result") or {}
        pred = _derived_keys(result0.get("profile"))
        labels = frozen_labels.get(sid) or r0.get("labels") or {}
        if pred and labels:
            for f in key_fields:
                if f not in labels or labels[f] == "":
                    continue
                field_total[f] += 1
                if pred.get(f) == labels[f]:
                    field_correct[f] += 1
                if f == "primary":
                    primary_confusion[str(labels[f])][str(pred.get(f) or "")] += 1
            if labels.get("pd_level") and labels["pd_level"] != "none":
                if pred.get("pd_level") == "none":
                    pd_miss_ids.append(sid)
            if pred.get("interface_final") == "rich_web_app" and labels.get(
                "interface_final"
            ) not in ("", "rich_web_app"):
                fp_rich.append(sid)
            if pred.get("deployment") == "on_prem_gpu" and labels.get("deployment") not in (
                "",
                "on_prem_gpu",
            ):
                fp_gpu.append(sid)

        # stability across runs
        if len(rows) >= 2:
            stability_n += 1
            profiles = [_derived_keys((r.get("result") or {}).get("profile")) for r in rows]
            if profiles and all(p == profiles[0] for p in profiles):
                identical_profile += 1
            hours_vals: list[tuple[float, float]] = []
            blocks_sets = []
            for r in rows:
                est = (r.get("result") or {}).get("estimate") or {}
                th = est.get("total_h") or [0, 0]
                hours_vals.append((float(th[0]), float(th[1])))
                kinds = tuple(
                    sorted(
                        str(b.get("kind") or "")
                        for b in ((r.get("result") or {}).get("blocks") or [])
                    )
                )
                blocks_sets.append(kinds)
            if hours_vals:
                max_hi = max(h[1] for h in hours_vals)
                min_lo = min(h[0] for h in hours_vals if h[0] > 0) if any(
                    h[0] > 0 for h in hours_vals
                ) else 0
                if min_lo > 0 and max_hi / min_lo <= 1.25:
                    hours_ok += 1
            if blocks_sets and all(b == blocks_sets[0] for b in blocks_sets):
                same_blocks += 1

        # band check from run 1, before min floor via price_mid_raw.
        # Skip micro-budgets below project floor — not our segment.
        est = result0.get("estimate") or {}
        budget = r0.get("budget_max")
        days_cap = r0.get("timeline_max_days")
        price_mid_raw = est.get("price_mid_raw")
        days = est.get("days") or [0, 0]
        days_mid = (float(days[0]) + float(days[1])) / 2.0
        cat = str(
            r0.get("category")
            or (pred.get("primary") if pred else "")
            or ""
        )
        budget_ok = budget is not None and float(budget) >= band_floor
        if price_mid_raw is not None and budget_ok and budget is not None:
            ratio = float(price_mid_raw) / float(budget)
            ratios_price.append(ratio)
            by_cat_price[cat].append(ratio)
            if BAND[0] <= ratio <= BAND[1]:
                price_in += 1
            elif ratio < BAND[0]:
                price_below += 1
            else:
                price_above += 1
            fam_h = _family_hours(est)
            total_f = sum(fam_h.values()) or 1.0
            for fam, h in fam_h.items():
                by_family_share[fam].append(h / total_f)

        if days_cap and budget_ok:
            ratio_d = days_mid / float(days_cap)
            ratios_days.append(ratio_d)
            if BAND[0] <= ratio_d <= BAND[1]:
                days_in += 1
            elif ratio_d < BAND[0]:
                days_below += 1
            else:
                days_above += 1

        qs = list(result0.get("questions") or []) + list(result0.get("open_questions") or [])
        q_counts.append(len(qs))
        for q in qs:
            q_keys[str(q.get("key") or "")] += 1

        for meta in result0.get("meta") or []:
            step = str(meta.get("step") or "?")
            step_n[step] += 1
            step_tokens[step] += int(meta.get("tokens") or 0)
            step_ms[step] += int(meta.get("latency_ms") or 0)
        if result0.get("error") or "provider_unavailable" in (result0.get("flags") or []):
            provider_errors += 1

    n_tasks = len(by_sample)
    accuracy = {
        f: (field_correct[f] / field_total[f] if field_total[f] else None)
        for f in key_fields
    }
    rates = cfg.rates
    catalog_changelog = list(getattr(cfg.catalog, "changelog", None) or [])
    # catalog may not expose changelog on model — read from dump
    cat_dump = cfg.catalog.model_dump() if hasattr(cfg.catalog, "model_dump") else {}
    rates_dump = cfg.rates_dict()

    report: dict[str, Any] = {
        "n_tasks": n_tasks,
        "n_run_rows": len(runs),
        "profile_accuracy": accuracy,
        "profile_counts": {f: field_total[f] for f in key_fields},
        "primary_confusion": {
            k: dict(v) for k, v in primary_confusion.items()
        },
        "pd_recall_miss_sample_ids": pd_miss_ids,
        "false_positive_rich_web_app": fp_rich,
        "false_positive_on_prem_gpu": fp_gpu,
        "stability": {
            "n": stability_n,
            "identical_profile_share": (
                identical_profile / stability_n if stability_n else None
            ),
            "hours_span_ok_share": hours_ok / stability_n if stability_n else None,
            "same_blocks_share": same_blocks / stability_n if stability_n else None,
        },
        "band": {
            "min_budget": band_floor,
            "price": {
                "n": len(ratios_price),
                "in_band": price_in,
                "below": price_below,
                "above": price_above,
                "median": statistics.median(ratios_price) if ratios_price else None,
            },
            "days": {
                "n": len(ratios_days),
                "in_band": days_in,
                "below": days_below,
                "above": days_above,
                "median": statistics.median(ratios_days) if ratios_days else None,
            },
            "by_category_price_median": {
                k: statistics.median(v) for k, v in sorted(by_cat_price.items()) if v
            },
            "by_family_hour_share_median": {
                k: statistics.median(v) for k, v in sorted(by_family_share.items()) if v
            },
        },
        "questions": {
            "mean_count": statistics.mean(q_counts) if q_counts else 0,
            "top_keys": q_keys.most_common(20),
        },
        "cost": {
            step: {
                "n": step_n[step],
                "tokens": step_tokens[step],
                "latency_ms": step_ms[step],
            }
            for step in sorted(step_n)
        },
        "provider_errors": provider_errors,
        "config_snapshot": {
            "rate": rates_dump.get("rate"),
            "k_agent": rates_dump.get("k_agent"),
            "min_project_price": rates_dump.get("min_project_price"),
            "rates_changelog": rates_dump.get("changelog") or getattr(rates, "changelog", None),
            "catalog_version": cat_dump.get("version"),
            "catalog_changelog_head": (cat_dump.get("changelog") or catalog_changelog)[:5],
        },
    }

    md = _render_md(report)
    return report, md


def _render_md(report: dict[str, Any]) -> str:
    lines: list[str] = [
        "# Estimator eval report",
        "",
        f"- tasks: {report['n_tasks']}",
        f"- run_rows: {report['n_run_rows']}",
        f"- provider_errors: {report['provider_errors']}",
        "",
        "## Profile accuracy",
    ]
    for f, acc in (report.get("profile_accuracy") or {}).items():
        n = (report.get("profile_counts") or {}).get(f, 0)
        lines.append(f"- {f}: {acc if acc is not None else 'n/a'} (n={n})")
    lines.append("")
    lines.append("## PD recall misses (labelled ≠ none, predicted none)")
    lines.append(
        ", ".join(str(i) for i in report.get("pd_recall_miss_sample_ids") or []) or "(none)"
    )
    lines.append("")
    lines.append("## False positives")
    lines.append(
        f"- rich_web_app: {report.get('false_positive_rich_web_app') or []}"
    )
    lines.append(
        f"- on_prem_gpu: {report.get('false_positive_on_prem_gpu') or []}"
    )
    st = report.get("stability") or {}
    lines.append("")
    lines.append("## Stability")
    lines.append(f"- identical_profile_share: {st.get('identical_profile_share')}")
    lines.append(f"- hours_span_ok_share: {st.get('hours_span_ok_share')}")
    lines.append(f"- same_blocks_share: {st.get('same_blocks_share')}")
    band = report.get("band") or {}
    lines.append("")
    lines.append(
        "## Band check (price_mid_raw / budget_max, days_mid / timeline_max; "
        f"budget_max ≥ {band.get('min_budget', DEFAULT_MIN_BAND_BUDGET):.0f})"
    )
    for kind in ("price", "days"):
        b = band.get(kind) or {}
        lines.append(
            f"- {kind}: n={b.get('n')} in={b.get('in_band')} below={b.get('below')} "
            f"above={b.get('above')} median={b.get('median')}"
        )
    lines.append("")
    lines.append("### By category (price median ratio)")
    for k, v in (band.get("by_category_price_median") or {}).items():
        lines.append(f"- {k or '(empty)'}: {v}")
    lines.append("")
    lines.append("### By block family (median hour share)")
    for k, v in (band.get("by_family_hour_share_median") or {}).items():
        lines.append(f"- {k}: {v}")
    q = report.get("questions") or {}
    lines.append("")
    lines.append("## Questions")
    lines.append(f"- mean_count: {q.get('mean_count')}")
    lines.append(f"- top_keys: {q.get('top_keys')}")
    lines.append("")
    lines.append("## Cost / latency")
    for step, info in (report.get("cost") or {}).items():
        lines.append(
            f"- {step}: n={info['n']} tokens={info['tokens']} latency_ms={info['latency_ms']}"
        )
    snap = report.get("config_snapshot") or {}
    lines.append("")
    lines.append("## Config snapshot")
    lines.append(f"- rate: {snap.get('rate')}")
    lines.append(f"- k_agent: {snap.get('k_agent')}")
    lines.append(f"- min_project_price: {snap.get('min_project_price')}")
    lines.append(f"- rates_changelog: {snap.get('rates_changelog')}")
    lines.append(f"- catalog_version: {snap.get('catalog_version')}")
    lines.append(f"- catalog_changelog_head: {snap.get('catalog_changelog_head')}")
    lines.append("")
    return "\n".join(lines)


def write_report(
    *,
    run_dir: Path,
    cfg: EstimatorConfig,
    frozen_path: Path | None = None,
) -> Path:
    report, md = build_report(run_dir=run_dir, cfg=cfg, frozen_path=frozen_path)
    (run_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    md_path = run_dir / "report.md"
    md_path.write_text(md, encoding="utf-8")
    return md_path
