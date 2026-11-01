"""Удаление старых файлов журнала KB-промахов (`kb_miss/YYYY-MM-DD.jsonl`) по сроку хранения.

Запуск: `uv run --locked python scripts/maintenance/prune_traces.py [--apply] [--dir PATH]
[--retention-days N]`. По умолчанию — сухой прогон (печатает список и количество, ничего
не удаляет). Значения по умолчанию — из активного профиля `config/app.yaml`
(`traces.dir`, `traces.retention_days`, `limits.day_timezone`).

`--apply` предназначен только для cron на сервере (S3). Агенты и тесты никогда не запускают
`--apply` на реальном `data/traces/` — только сухой прогон или временный каталог.
Другие файлы не трогаются: только `kb_miss/<дата>.jsonl` старше срока (по дате в имени).
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "src"))

from core.settings import Settings  # noqa: E402  (src/ added to sys.path above)

MISS_SUBDIR = "kb_miss"
_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})\.jsonl$")


def find_expired(traces_dir: Path, retention_days: int, today: date) -> list[Path]:
    """`kb_miss/YYYY-MM-DD.jsonl` с датой раньше `today - retention_days`."""
    folder = traces_dir / MISS_SUBDIR
    if not folder.is_dir():
        return []
    cutoff = today - timedelta(days=retention_days)
    out: list[Path] = []
    for path in sorted(folder.iterdir()):
        match = _NAME.match(path.name)
        if not match or not path.is_file():
            continue
        try:
            day = date.fromisoformat(match.group(1))
        except ValueError:
            continue
        if day < cutoff:
            out.append(path)
    return out


def main(argv: list[str] | None = None) -> int:
    settings = Settings()
    parser = argparse.ArgumentParser(description="Prune KB-miss trace files older than retention.")
    parser.add_argument("--apply", action="store_true", help="delete (default: dry run)")
    parser.add_argument("--dir", type=Path, default=settings.traces_dir, help="traces dir")
    parser.add_argument(
        "--retention-days",
        type=int,
        default=settings.profile.traces.retention_days,
        help="keep files of the last N days",
    )
    args = parser.parse_args(argv)
    if args.retention_days < 1:
        parser.error("--retention-days must be >= 1")
    today = datetime.now(settings.day_timezone).date()
    expired = find_expired(args.dir, args.retention_days, today)
    mode = "apply" if args.apply else "dry-run"
    for path in expired:
        print(f"{mode}: {path}")
        if args.apply:
            path.unlink()
    print(f"{mode}: {len(expired)} file(s) older than {args.retention_days} day(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
