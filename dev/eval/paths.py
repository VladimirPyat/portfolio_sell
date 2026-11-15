"""Default eval work / results paths."""

from __future__ import annotations

from pathlib import Path

from core.settings import Settings, get_settings


def work_dir(settings: Settings | None = None) -> Path:
    s = settings or get_settings()
    return s.repo_root / "data" / "eval" / "work" / "estimator"


def results_dir(settings: Settings | None = None) -> Path:
    s = settings or get_settings()
    return s.repo_root / "data" / "eval" / "results" / "estimator"


def csv_path(settings: Settings | None = None) -> Path:
    s = settings or get_settings()
    return s.repo_root / "docs" / "output.csv"
