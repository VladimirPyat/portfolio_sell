"""Stratified eval sample from profiles_all + CSV."""

from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

from dev.analogs_build.csv_io import read_projects
from guard.redact import redact_text


def _load_profiles(path: Path) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    if not path.is_file():
        return out
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not data.get("ok"):
                continue
            pid = str(data.get("project_id") or "")
            if pid:
                out[pid] = data
    return out


def _ai_scope(profile_obj: dict[str, Any]) -> str | None:
    facts = (profile_obj.get("profile") or {}).get("facts") or {}
    scope = (facts.get("ai_scope") or {}).get("value")
    return str(scope) if scope else None


def _primary(profile_obj: dict[str, Any]) -> str:
    facts = (profile_obj.get("profile") or {}).get("facts") or {}
    tt = facts.get("task_types") or {}
    return str(tt.get("primary") or "")


def build_sample(
    *,
    profiles_path: Path,
    csv_path: Path,
    out_path: Path,
    n: int = 55,
    seed: int = 42,
) -> dict[str, int]:
    profiles = _load_profiles(profiles_path)
    projects = {p.project_id: p for p in read_projects(csv_path)}

    eligible: list[dict[str, Any]] = []
    for pid, pdata in profiles.items():
        row = projects.get(pid)
        if row is None:
            continue
        scope = _ai_scope(pdata)
        if scope not in ("ai_core", "ai_partial"):
            continue
        if row.budget_max is None or row.timeline_max_days is None:
            continue
        # Below project floor — micro freelance tasks, out of our segment.
        if float(row.budget_max) < 30_000:
            continue
        primary = _primary(pdata)
        if not primary:
            continue
        eligible.append(
            {
                "project_id": pid,
                "primary": primary,
                "responses": row.responses_count or 0,
                "row": row,
                "profile": pdata,
            }
        )

    by_cat: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in eligible:
        by_cat[item["primary"]].append(item)

    rng = random.Random(seed)
    for cat in by_cat:
        by_cat[cat].sort(key=lambda x: (-(x["responses"] >= 3), -x["responses"], x["project_id"]))
        # shuffle ties lightly but keep preference order via stable secondary key
        preferred = [x for x in by_cat[cat] if x["responses"] >= 3]
        other = [x for x in by_cat[cat] if x["responses"] < 3]
        rng.shuffle(preferred)
        rng.shuffle(other)
        by_cat[cat] = preferred + other

    categories = sorted(by_cat.keys())
    if not categories:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text("", encoding="utf-8")
        return {}

    # Ensure ≥2 per category where available, then fill proportionally to n.
    chosen: list[dict[str, Any]] = []
    chosen_ids: set[str] = set()
    per_cat_counts: dict[str, int] = {c: 0 for c in categories}

    def take(cat: str, k: int) -> None:
        pool = by_cat[cat]
        for item in pool:
            if per_cat_counts[cat] >= k:
                break
            if item["project_id"] in chosen_ids:
                continue
            chosen.append(item)
            chosen_ids.add(item["project_id"])
            per_cat_counts[cat] += 1

    for cat in categories:
        avail = len(by_cat[cat])
        take(cat, min(2, avail))

    remaining = max(0, n - len(chosen))
    if remaining > 0 and eligible:
        # proportional extras by category size among leftover seats
        weights = {c: len(by_cat[c]) for c in categories}
        total_w = sum(weights.values()) or 1
        extras = {c: int(remaining * weights[c] / total_w) for c in categories}
        # distribute leftover seats by largest remainder
        assigned = sum(extras.values())
        remainders = sorted(
            categories,
            key=lambda c: (remaining * weights[c] / total_w) - extras[c],
            reverse=True,
        )
        for c in remainders:
            if assigned >= remaining:
                break
            extras[c] += 1
            assigned += 1
        for cat in categories:
            target = per_cat_counts[cat] + extras[cat]
            take(cat, min(target, len(by_cat[cat])))

    # If still short, fill from any leftover preferring responses ≥ 3
    if len(chosen) < n:
        rest = [x for x in eligible if x["project_id"] not in chosen_ids]
        rest.sort(key=lambda x: (-(x["responses"] >= 3), -x["responses"], x["project_id"]))
        for item in rest:
            if len(chosen) >= n:
                break
            chosen.append(item)
            chosen_ids.add(item["project_id"])
            per_cat_counts[item["primary"]] = per_cat_counts.get(item["primary"], 0) + 1

    chosen = chosen[:n]
    # stable order by category then project_id
    chosen.sort(key=lambda x: (x["primary"], x["project_id"]))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    counts: dict[str, int] = defaultdict(int)
    for i, item in enumerate(chosen, start=1):
        row = item["row"]
        redacted = redact_text(row.description).text_redacted
        rec = {
            "sample_id": i,
            "project_id": row.project_id,
            "title": row.title,
            "url": row.url,
            "description_redacted": redacted,
            "budget_max": row.budget_max,
            "timeline_max_days": row.timeline_max_days,
            "responses_count": row.responses_count,
            "category": item["primary"],
            "ai_scope": _ai_scope(item["profile"]),
        }
        lines.append(json.dumps(rec, ensure_ascii=False))
        counts[item["primary"]] += 1

    out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return dict(counts)
