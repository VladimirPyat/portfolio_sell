"""Export / import owner review CSV for frozen labels."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from estimator.config import EstimatorConfig

REVIEW_FIELDS = (
    "ai_scope",
    "primary",
    "pd_level",
    "deployment",
    "accuracy_tier",
    "latency_tier",
    "interface_final",
    "corpus_size",
)


def _key_values(profile: dict[str, Any]) -> dict[str, str]:
    facts = profile.get("facts") or {}
    derived = profile.get("derived") or {}
    tt = facts.get("task_types") or {}
    corpus = (facts.get("corpus_size") or {}).get("value")
    # prefer assumption default if unknown
    if corpus is None or (facts.get("corpus_size") or {}).get("confidence") == "unknown":
        for a in profile.get("assumptions") or []:
            if a.get("field") == "corpus_size":
                corpus = a.get("value_used")
                break
    ai_scope = (facts.get("ai_scope") or {}).get("value")
    if ai_scope is None or (facts.get("ai_scope") or {}).get("confidence") == "unknown":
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


def _allowed_map(cfg: EstimatorConfig) -> dict[str, list[str]]:
    voc = cfg.profile.vocabularies
    return {
        "ai_scope": list(voc.get("ai_scope") or []),
        "primary": sorted(cfg.profile.task_types.keys()),
        "pd_level": ["none", "ordinary", "sensitive"],
        "deployment": ["cloud", "ru_cloud", "on_prem_cpu", "on_prem_gpu"],
        "accuracy_tier": ["standard", "high", "critical"],
        "latency_tier": [
            "batch",
            "interactive",
            "streamed_long",
            "realtime_voice",
            "realtime_vision",
        ],
        "interface_final": list(voc.get("interface") or []),
        "corpus_size": list(voc.get("corpus_size") or []),
    }


def write_values_md(path: Path, cfg: EstimatorConfig) -> None:
    allowed = _allowed_map(cfg)
    lines = ["# Allowed values for labels_review.csv", ""]
    for field, vals in allowed.items():
        lines.append(f"## {field}")
        lines.append(", ".join(f"`{v}`" for v in vals))
        lines.append("")
    lines.append("Empty `*_owner` cell = accept prelabel.")
    lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def review_export(
    *,
    sample_path: Path,
    prelabel_path: Path,
    out_csv: Path,
    values_md: Path,
    cfg: EstimatorConfig,
) -> int:
    samples: dict[int, dict[str, Any]] = {}
    with sample_path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            samples[int(data["sample_id"])] = data

    prelabels: dict[int, dict[str, Any]] = {}
    if prelabel_path.is_file():
        with prelabel_path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                data = json.loads(line)
                if data.get("ok"):
                    prelabels[int(data["sample_id"])] = data

    header = [
        "sample_id",
        "title",
        "url",
        "budget_max",
        "timeline_max_days",
    ]
    for field in REVIEW_FIELDS:
        header.append(f"{field}_pre")
        header.append(f"{field}_owner")
    header.append("comment")

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    # UTF-8 with BOM for Excel
    with out_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=header)
        writer.writeheader()
        for sid in sorted(samples):
            sample = samples[sid]
            pre = prelabels.get(sid)
            keys = _key_values(pre["profile"]) if pre else {f: "" for f in REVIEW_FIELDS}
            row: dict[str, Any] = {
                "sample_id": sid,
                "title": sample.get("title") or "",
                "url": sample.get("url") or "",
                "budget_max": sample.get("budget_max") or "",
                "timeline_max_days": sample.get("timeline_max_days") or "",
                "comment": "",
            }
            for field in REVIEW_FIELDS:
                row[f"{field}_pre"] = keys.get(field, "")
                row[f"{field}_owner"] = ""
            writer.writerow(row)

    write_values_md(values_md, cfg)
    return len(samples)


def review_import(
    *,
    review_csv: Path,
    prelabel_path: Path,
    out_frozen: Path,
    cfg: EstimatorConfig,
) -> dict[str, int]:
    allowed = _allowed_map(cfg)
    prelabels: dict[int, dict[str, Any]] = {}
    with prelabel_path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            if data.get("ok"):
                prelabels[int(data["sample_id"])] = data

    changes: Counter[str] = Counter()
    frozen_lines: list[str] = []
    errors = 0

    with review_csv.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            sid = int(row["sample_id"])
            pre = prelabels.get(sid)
            if pre is None:
                errors += 1
                continue
            profile = json.loads(json.dumps(pre["profile"]))  # deep copy
            keys = _key_values(profile)
            final: dict[str, str] = {}
            for field in REVIEW_FIELDS:
                owner = (row.get(f"{field}_owner") or "").strip()
                pre_val = (row.get(f"{field}_pre") or keys.get(field) or "").strip()
                chosen = owner if owner else pre_val
                if owner and owner != pre_val:
                    changes[field] += 1
                if chosen and chosen not in allowed[field]:
                    errors += 1
                    continue
                final[field] = chosen

            # apply owner overrides into profile structure
            facts = profile.setdefault("facts", {})
            derived = profile.setdefault("derived", {})
            if "ai_scope" in final:
                facts.setdefault("ai_scope", {})["value"] = final["ai_scope"] or None
                facts["ai_scope"]["confidence"] = "stated"
            if "primary" in final:
                tt = facts.setdefault("task_types", {})
                tt["primary"] = final["primary"] or None
                tt["confidence"] = "stated"
            if "corpus_size" in final:
                facts.setdefault("corpus_size", {})["value"] = final["corpus_size"] or None
                facts["corpus_size"]["confidence"] = "stated"
            for dfield in (
                "pd_level",
                "deployment",
                "accuracy_tier",
                "latency_tier",
                "interface_final",
            ):
                if dfield in final and final[dfield]:
                    derived[dfield] = final[dfield]

            frozen_lines.append(
                json.dumps(
                    {
                        "sample_id": sid,
                        "project_id": pre.get("project_id"),
                        "labels": final,
                        "profile": profile,
                        "comment": (row.get("comment") or "").strip(),
                    },
                    ensure_ascii=False,
                )
            )

    out_frozen.parent.mkdir(parents=True, exist_ok=True)
    out_frozen.write_text(
        "\n".join(frozen_lines) + ("\n" if frozen_lines else ""), encoding="utf-8"
    )
    result = {f"changed_{k}": v for k, v in changes.items()}
    result["frozen"] = len(frozen_lines)
    result["errors"] = errors
    return result
