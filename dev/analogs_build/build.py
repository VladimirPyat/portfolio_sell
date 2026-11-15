"""Profile each CSV row → analog index JSONL + counts-only build report."""

from __future__ import annotations

import json
import logging
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from typing import Any

from analogs.tags import build_analog_tags
from core.settings import Settings, get_settings
from dev.analogs_build.csv_io import CsvProject, read_projects
from estimator.config import EstimatorConfig, load_estimator_config
from estimator.profile_rules import derive_profile
from estimator.schemas import Profile, StepMeta
from estimator.steps import LlmFactory, StepError, run_profile_step
from guard.redact import redact_text
from llm.client import create_task_client

log = logging.getLogger(__name__)


@dataclass
class BuildStats:
    rows_total: int = 0
    with_bids: int = 0
    profiled: int = 0
    skipped_cache: int = 0
    failures: int = 0
    tokens: int = 0
    by_ai_scope: Counter[str] = field(default_factory=Counter)
    by_category: Counter[str] = field(default_factory=Counter)
    duration_s: float = 0.0


def _llm_factory(settings: Settings) -> LlmFactory:
    def factory(task_name: str):  # type: ignore[no-untyped-def]
        return create_task_client(task_name, settings=settings)

    return factory


def _load_done_ids(path: Path) -> set[str]:
    done: set[str] = set()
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
            pid = data.get("project_id")
            if pid and data.get("ok"):
                done.add(str(pid))
    return done


def _append_jsonl(path: Path, obj: dict[str, Any], lock: Lock) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(obj, ensure_ascii=False) + "\n"
    with lock:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line)


def _profile_one(
    row: CsvProject,
    *,
    cfg: EstimatorConfig,
    llm_factory: LlmFactory,
) -> tuple[Profile | None, StepMeta | None, str | None]:
    if not row.description.strip():
        return None, None, "empty_description"
    redacted = redact_text(row.description).text_redacted
    try:
        client = llm_factory("estimate_profile")
        facts, meta = run_profile_step(redacted, client=client, cfg=cfg, votes=1)
        profile = derive_profile(
            facts, cfg, prompt_version=meta.prompt_version, model=meta.model
        )
        return profile, meta, None
    except StepError as exc:
        return None, None, exc.code
    except Exception as exc:  # noqa: BLE001 — record and continue batch
        return None, None, type(exc).__name__


def _resolved_ai_scope(profile: Profile, cfg: EstimatorConfig) -> str:
    for a in profile.assumptions:
        if a.field == "ai_scope":
            return str(a.value_used)
    val = profile.facts.ai_scope.value
    if val is None or profile.facts.ai_scope.confidence == "unknown":
        return str(cfg.profile.defaults.get("ai_scope") or "ai_core")
    return str(val)


def _index_row(
    local_id: int,
    profile: Profile,
    row: CsvProject,
    cfg: EstimatorConfig,
) -> dict[str, Any]:
    primary = profile.facts.task_types.primary or ""
    family = ""
    if primary and primary in cfg.profile.task_types:
        family = cfg.profile.task_types[primary].family
    return {
        "id": local_id,
        "ai_scope": _resolved_ai_scope(profile, cfg),
        "category": primary,
        "family": family,
        "tags": build_analog_tags(profile),
        "budget_max": row.budget_max,
        "timeline_max_days": row.timeline_max_days,
        "responses": row.responses_count if row.responses_count is not None else 0,
    }


def _write_report(path: Path, stats: BuildStats) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Analog index build report",
        "",
        f"- rows_total: {stats.rows_total}",
        f"- with_bids: {stats.with_bids}",
        f"- profiled_ok: {stats.profiled}",
        f"- skipped_cache: {stats.skipped_cache}",
        f"- failures: {stats.failures}",
        f"- tokens: {stats.tokens}",
        f"- duration_s: {stats.duration_s:.1f}",
        "",
        "## ai_scope",
    ]
    for key, n in sorted(stats.by_ai_scope.items()):
        lines.append(f"- {key}: {n}")
    lines.append("")
    lines.append("## category")
    for key, n in sorted(stats.by_category.items()):
        lines.append(f"- {key or '(empty)'}: {n}")
    lines.append("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_build(
    *,
    csv_path: Path,
    work_dir: Path,
    index_path: Path,
    report_path: Path,
    cfg: EstimatorConfig,
    llm_factory: LlmFactory,
    limit: int | None = None,
    concurrency: int = 4,
) -> BuildStats:
    projects = read_projects(csv_path)
    if limit is not None:
        projects = projects[: max(0, limit)]

    profiles_path = work_dir / "profiles_all.jsonl"
    id_map_path = work_dir / "index_id_map.jsonl"
    work_dir.mkdir(parents=True, exist_ok=True)

    done = _load_done_ids(profiles_path)
    stats = BuildStats(rows_total=len(projects))
    lock = Lock()
    t0 = time.perf_counter()

    # Rebuild index from full cache + new rows at the end; process missing only.
    todo = [p for p in projects if p.project_id not in done]
    stats.skipped_cache = len(projects) - len(todo)

    def work(row: CsvProject) -> None:
        profile, meta, err = _profile_one(row, cfg=cfg, llm_factory=llm_factory)
        tokens = int(meta.tokens or 0) if meta else 0
        if profile is None:
            _append_jsonl(
                profiles_path,
                {
                    "project_id": row.project_id,
                    "ok": False,
                    "error": err,
                    "tokens": tokens,
                },
                lock,
            )
            with lock:
                stats.failures += 1
                stats.tokens += tokens
            log.warning(
                "analogs_build_fail project_id=%s error=%s", row.project_id, err
            )
            return
        payload = {
            "project_id": row.project_id,
            "ok": True,
            "profile": profile.model_dump(),
            "budget_max": row.budget_max,
            "timeline_max_days": row.timeline_max_days,
            "responses_count": row.responses_count,
            "tokens": tokens,
            "model": meta.model if meta else None,
            "prompt_version": meta.prompt_version if meta else None,
        }
        _append_jsonl(profiles_path, payload, lock)
        with lock:
            stats.tokens += tokens
            stats.profiled += 1
        log.info(
            "analogs_build_ok project_id=%s tokens=%s category=%s",
            row.project_id,
            tokens,
            profile.facts.task_types.primary,
        )

    if todo:
        workers = max(1, concurrency)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(work, row) for row in todo]
            for fut in as_completed(futs):
                fut.result()

    # Write index + id map from successful profiles for projects in this CSV slice
    by_pid: dict[str, dict[str, Any]] = {}
    if profiles_path.is_file():
        with profiles_path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if data.get("ok") and data.get("project_id"):
                    by_pid[str(data["project_id"])] = data

    index_path.parent.mkdir(parents=True, exist_ok=True)
    id_map_path.parent.mkdir(parents=True, exist_ok=True)
    index_lines: list[str] = []
    map_lines: list[str] = []
    local_id = 0
    for row in projects:
        cached = by_pid.get(row.project_id)
        if not cached:
            continue
        profile = Profile.model_validate(cached["profile"])
        local_id += 1
        idx = _index_row(local_id, profile, row, cfg)
        index_lines.append(json.dumps(idx, ensure_ascii=False))
        map_lines.append(
            json.dumps(
                {"id": local_id, "project_id": row.project_id}, ensure_ascii=False
            )
        )
        scope = str(idx["ai_scope"] or "")
        cat = str(idx["category"] or "")
        stats.by_ai_scope[scope] += 1
        stats.by_category[cat] += 1
        if row.budget_max is not None and row.timeline_max_days is not None:
            stats.with_bids += 1

    index_path.write_text(
        ("\n".join(index_lines) + ("\n" if index_lines else "")), encoding="utf-8"
    )
    id_map_path.write_text(
        ("\n".join(map_lines) + ("\n" if map_lines else "")), encoding="utf-8"
    )
    stats.profiled = local_id  # final index size
    stats.duration_s = time.perf_counter() - t0
    _write_report(report_path, stats)
    log.info(
        "analogs_build_done index_rows=%s failures=%s tokens=%s duration_s=%.1f",
        local_id,
        stats.failures,
        stats.tokens,
        stats.duration_s,
    )
    return stats


def default_paths(settings: Settings | None = None) -> tuple[Path, Path, Path, Path]:
    s = settings or get_settings()
    root = s.repo_root
    csv_path = root / "docs" / "output.csv"
    work_dir = root / "data" / "eval" / "work" / "estimator"
    index_path = root / "data" / "analogs" / "index.jsonl"
    report_path = root / "data" / "analogs" / "build_report.md"
    return csv_path, work_dir, index_path, report_path


def load_cfg(settings: Settings | None = None) -> EstimatorConfig:
    s = settings or get_settings()
    config_dir = Path(s.profile.estimate.config_dir)
    if not config_dir.is_absolute():
        config_dir = s.repo_root / config_dir
    return load_estimator_config(config_dir)


def make_live_factory(settings: Settings | None = None) -> LlmFactory:
    return _llm_factory(settings or get_settings())


FactoryMaker = Callable[[], LlmFactory]
