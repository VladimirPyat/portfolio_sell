"""CLI: `python -m dev.analogs_build build …`."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from core.logging_setup import setup_logging
from core.settings import get_settings
from dev.analogs_build.build import default_paths, load_cfg, make_live_factory, run_build


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m dev.analogs_build")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="CSV → profile cache + analogs index")
    b.add_argument("--limit", type=int, default=None)
    b.add_argument("--concurrency", type=int, default=4)
    b.add_argument("--csv", type=Path, default=None)
    b.add_argument("--work-dir", type=Path, default=None)
    b.add_argument("--index", type=Path, default=None)
    b.add_argument("--report", type=Path, default=None)
    b.add_argument(
        "--fake-llm",
        action="store_true",
        help="Dev-only deterministic fake LLM (never default)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.cmd != "build":
        parser.error(f"unknown command {args.cmd}")
        return 2

    settings = get_settings()
    setup_logging(settings.profile.log_level)
    csv_path, work_dir, index_path, report_path = default_paths(settings)
    if args.csv is not None:
        csv_path = args.csv
    if args.work_dir is not None:
        work_dir = args.work_dir
    if args.index is not None:
        index_path = args.index
    if args.report is not None:
        report_path = args.report

    cfg = load_cfg(settings)
    if args.fake_llm:
        from dev.eval.fake_llm import make_fake_factory

        factory = make_fake_factory(cfg)
    else:
        factory = make_live_factory(settings)

    stats = run_build(
        csv_path=csv_path,
        work_dir=work_dir,
        index_path=index_path,
        report_path=report_path,
        cfg=cfg,
        llm_factory=factory,
        limit=args.limit,
        concurrency=args.concurrency,
    )
    print(
        f"index={index_path} rows={stats.profiled} failures={stats.failures} "
        f"tokens={stats.tokens} report={report_path}"
    )
    return 0 if stats.failures == 0 or stats.profiled > 0 else 1


if __name__ == "__main__":
    logging.getLogger(__name__)
    sys.exit(main())
