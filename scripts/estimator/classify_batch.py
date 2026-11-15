#!/usr/bin/env python3
"""Live classify ТЗ texts via estimate_profile (Qwen) + derive_project_type.

Writes JSONL + CSV summary. No titles from confidential CSV — only redacted
descriptions already in the eval sample / fixture files.

Usage (from repo root):
  source scripts/dev/env.sh
  uv run --locked python scripts/estimator/classify_batch.py \\
    --sample data/eval/work/estimator/sample.jsonl \\
    --fixtures tests/fixtures/estimator/kp_samples \\
    --out data/tmp/classify_batch/
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


def _load_jobs(sample: Path | None, fixtures: Path | None) -> list[dict[str, str]]:
    jobs: list[dict[str, str]] = []
    if sample and sample.is_file():
        for line in sample.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            tz = (row.get("description_redacted") or "").strip()
            if not tz:
                continue
            jobs.append(
                {
                    "id": f"sample_{row.get('sample_id')}",
                    "source": "sample",
                    "fl_category": str(row.get("category") or ""),
                    "tz": tz,
                }
            )
    if fixtures and fixtures.is_dir():
        for tz_path in sorted(fixtures.glob("*/tz.md")):
            jobs.append(
                {
                    "id": f"fixture_{tz_path.parent.name}",
                    "source": "fixture",
                    "fl_category": "",
                    "tz": tz_path.read_text(encoding="utf-8"),
                }
            )
    return jobs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=Path, default=None)
    ap.add_argument("--fixtures", type=Path, default=None)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=0, help="0 = all")
    args = ap.parse_args()

    from core.logging_setup import setup_logging
    from core.settings import get_settings
    from estimator.config import load_estimator_config
    from estimator.profile_rules import derive_profile
    from estimator.steps import run_profile_step
    from llm.client import create_task_client

    settings = get_settings()
    setup_logging(settings.profile.log_level)
    cfg = load_estimator_config(settings.config_dir)
    client = create_task_client("estimate_profile", settings=settings)

    jobs = _load_jobs(args.sample, args.fixtures)
    if args.limit > 0:
        jobs = jobs[: args.limit]
    if not jobs:
        print("No jobs", file=sys.stderr)
        return 2

    args.out.mkdir(parents=True, exist_ok=True)
    jsonl_path = args.out / "classify.jsonl"
    csv_path = args.out / "classify.csv"

    rows_out: list[dict[str, object]] = []
    with jsonl_path.open("w", encoding="utf-8") as jf:
        for i, job in enumerate(jobs, 1):
            print(f"[{i}/{len(jobs)}] {job['id']} …", flush=True)
            try:
                facts, meta = run_profile_step(job["tz"], client=client, cfg=cfg, votes=1)
                profile = derive_profile(facts, cfg)
                derived = profile.derived
                rec = {
                    "id": job["id"],
                    "source": job["source"],
                    "fl_category": job["fl_category"],
                    "ok": True,
                    "gate": derived.gate,
                    "project_type": derived.project_type,
                    "modality_llm": facts.modality.value,
                    "mode_llm": facts.mode.value,
                    "project_type_llm": facts.project_type.value,
                    "task_primary": facts.task_types.primary,
                    "reason": facts.classification_reason.value,
                    "quote": facts.classification_reason.evidence
                    or facts.project_type.evidence
                    or facts.task_types.evidence,
                    "modality_quote": facts.modality.evidence,
                    "mode_quote": facts.mode.evidence,
                    "flags": list(profile.flags),
                    "tokens": getattr(meta, "total_tokens", None)
                    or getattr(meta, "tokens", None),
                    "latency_ms": getattr(meta, "latency_ms", None),
                    "tz_chars": len(job["tz"]),
                }
            except Exception as exc:  # noqa: BLE001 — batch must continue
                rec = {
                    "id": job["id"],
                    "source": job["source"],
                    "fl_category": job["fl_category"],
                    "ok": False,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            rows_out.append(rec)
            jf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            jf.flush()

    fieldnames = [
        "id",
        "source",
        "fl_category",
        "ok",
        "gate",
        "project_type",
        "modality_llm",
        "mode_llm",
        "project_type_llm",
        "task_primary",
        "reason",
        "quote",
        "error",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as cf:
        w = csv.DictWriter(cf, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows_out:
            w.writerow(r)

    ok = sum(1 for r in rows_out if r.get("ok"))
    from collections import Counter

    types = Counter(str(r.get("project_type")) for r in rows_out if r.get("ok"))
    print(f"done ok={ok}/{len(rows_out)} → {jsonl_path}")
    print("project_type counts:", dict(types))
    return 0 if ok == len(rows_out) else 1


if __name__ == "__main__":
    raise SystemExit(main())
