"""Run estimator × N on frozen / sample tasks (resumable)."""

from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any

from core.settings import EstimateConfig, Settings, get_settings
from estimator.config import EstimatorConfig, load_estimator_config
from estimator.pipeline import EstimatorDeps, estimate
from estimator.steps import LlmFactory

log = logging.getLogger(__name__)


def _load_tasks(
    sample_path: Path, frozen_path: Path | None
) -> list[dict[str, Any]]:
    samples: dict[int, dict[str, Any]] = {}
    with sample_path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            samples[int(data["sample_id"])] = data

    if frozen_path is not None and frozen_path.is_file():
        tasks: list[dict[str, Any]] = []
        with frozen_path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                fr = json.loads(line)
                sid = int(fr["sample_id"])
                sample = samples.get(sid)
                if sample is None:
                    continue
                tasks.append(
                    {
                        "sample_id": sid,
                        "description": sample.get("description_redacted") or "",
                        "budget_max": sample.get("budget_max"),
                        "timeline_max_days": sample.get("timeline_max_days"),
                        "labels": fr.get("labels"),
                        "category": sample.get("category"),
                    }
                )
        return tasks

    return [
        {
            "sample_id": int(s["sample_id"]),
            "description": s.get("description_redacted") or "",
            "budget_max": s.get("budget_max"),
            "timeline_max_days": s.get("timeline_max_days"),
            "labels": None,
            "category": s.get("category"),
        }
        for s in samples.values()
    ]


def _done_keys(path: Path) -> set[tuple[int, int]]:
    done: set[tuple[int, int]] = set()
    if not path.is_file():
        return done
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            done.add((int(data["sample_id"]), int(data["run_no"])))
    return done


def run_eval(
    *,
    sample_path: Path,
    frozen_path: Path | None,
    run_dir: Path,
    cfg: EstimatorConfig,
    runtime: EstimateConfig,
    llm_factory: LlmFactory,
    repo_root: Path,
    runs: int = 3,
    concurrency: int = 4,
    sample_ids: set[int] | None = None,
    min_budget: float | None = None,
) -> dict[str, int]:
    tasks = _load_tasks(sample_path, frozen_path)
    if sample_ids is not None:
        tasks = [t for t in tasks if int(t["sample_id"]) in sample_ids]
    if min_budget is not None:
        tasks = [
            t
            for t in tasks
            if t.get("budget_max") is not None and float(t["budget_max"]) >= min_budget
        ]
    run_dir.mkdir(parents=True, exist_ok=True)
    out_path = run_dir / "runs.jsonl"
    done = _done_keys(out_path)
    lock = Lock()
    ok = fail = skipped = 0
    t0 = time.perf_counter()

    jobs: list[tuple[dict[str, Any], int]] = []
    for task in tasks:
        for run_no in range(1, runs + 1):
            key = (int(task["sample_id"]), run_no)
            if key in done:
                skipped += 1
                continue
            jobs.append((task, run_no))

    deps = EstimatorDeps(
        llm_factory=llm_factory,
        config=cfg,
        runtime=runtime,
        repo_root=repo_root,
    )

    def one(task: dict[str, Any], run_no: int) -> None:
        nonlocal ok, fail
        sid = int(task["sample_id"])
        try:
            result = estimate(
                str(task["description"]),
                policy="defer_in_kp",
                deps=deps,
            )
            payload = {
                "sample_id": sid,
                "run_no": run_no,
                "budget_max": task.get("budget_max"),
                "timeline_max_days": task.get("timeline_max_days"),
                "category": task.get("category"),
                "labels": task.get("labels"),
                "result": result.model_dump(),
            }
            with lock:
                with out_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
                ok += 1
            log.info(
                "eval_run_ok sample_id=%s run_no=%s status=%s",
                sid,
                run_no,
                result.status,
            )
        except Exception as exc:  # noqa: BLE001
            with lock:
                with out_path.open("a", encoding="utf-8") as fh:
                    fh.write(
                        json.dumps(
                            {
                                "sample_id": sid,
                                "run_no": run_no,
                                "error": type(exc).__name__,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                fail += 1
            log.warning(
                "eval_run_fail sample_id=%s run_no=%s err=%s",
                sid,
                run_no,
                type(exc).__name__,
            )

    if jobs:
        with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
            futs = [pool.submit(one, t, n) for t, n in jobs]
            for fut in as_completed(futs):
                fut.result()

    return {
        "ok": ok,
        "fail": fail,
        "skipped": skipped,
        "duration_s": int(time.perf_counter() - t0),
    }


def new_run_id() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def load_estimator_bundle(
    settings: Settings | None = None,
) -> tuple[EstimatorConfig, EstimateConfig, Path]:
    s = settings or get_settings()
    config_dir = Path(s.profile.estimate.config_dir)
    if not config_dir.is_absolute():
        config_dir = s.repo_root / config_dir
    return load_estimator_config(config_dir), s.profile.estimate, s.repo_root
