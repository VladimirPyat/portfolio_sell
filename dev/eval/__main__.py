"""CLI: `python -m dev.eval <cmd>` — estimate + sample / prelabel / review / run / report."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from core.logging_setup import setup_logging
from core.settings import get_settings
from dev.eval import paths as eval_paths
from dev.eval.prelabel import run_prelabel
from dev.eval.report import write_report
from dev.eval.review import review_export, review_import
from dev.eval.run_eval import load_estimator_bundle, new_run_id, run_eval
from dev.eval.sample import build_sample
from estimator import EstimatorDeps, estimate, load_estimator_config
from llm.client import create_task_client


def _llm_factory(settings):  # type: ignore[no-untyped-def]
    def factory(task_name: str):  # type: ignore[no-untyped-def]
        return create_task_client(task_name, settings=settings)

    return factory


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m dev.eval")
    sub = parser.add_subparsers(dest="cmd", required=True)

    est = sub.add_parser("estimate", help="Run estimator on a ТЗ file")
    est.add_argument("--tz", required=True, type=Path, help="Path to ТЗ text file")
    est.add_argument(
        "--policy",
        choices=("ask_now", "defer_in_kp"),
        default=None,
        help="Override clarification_policy",
    )
    est.add_argument(
        "--answers",
        type=Path,
        default=None,
        help="JSON file: [{question_key, answer_text}, ...]",
    )
    est.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Write full EstimateResult JSON here (default: stdout summary only)",
    )
    est.add_argument(
        "--json-stdout",
        action="store_true",
        help="Print full JSON to stdout instead of the Russian summary",
    )
    est.add_argument("--fake-llm", action="store_true", help="Dev-only fake LLM")
    est.add_argument(
        "--pipeline",
        choices=("composer", "legacy"),
        default=None,
        help="Override estimate pipeline (default: config estimate.pipeline / composer)",
    )
    est.add_argument(
        "--verbose-hours",
        action="store_true",
        help="Include unit hours in the stdout summary",
    )
    est.add_argument(
        "--kp-out",
        type=Path,
        default=None,
        help="Write KpDocument JSON (composer path)",
    )
    est.add_argument(
        "--kp-text-out",
        type=Path,
        default=None,
        help="Write rendered plain-text КП",
    )

    samp = sub.add_parser("sample", help="Stratified eval sample from profiles_all")
    samp.add_argument("--n", type=int, default=55)
    samp.add_argument("--seed", type=int, default=42)
    samp.add_argument("--work-dir", type=Path, default=None)
    samp.add_argument("--csv", type=Path, default=None)

    pre = sub.add_parser("prelabel", help="estimate_prelabel on sample")
    pre.add_argument("--concurrency", type=int, default=4)
    pre.add_argument("--work-dir", type=Path, default=None)
    pre.add_argument("--fake-llm", action="store_true")

    rexp = sub.add_parser("review-export", help="Write labels_review.csv for owner")
    rexp.add_argument("--work-dir", type=Path, default=None)

    rimp = sub.add_parser("review-import", help="Import owner CSV → labels_frozen.jsonl")
    rimp.add_argument("--work-dir", type=Path, default=None)
    rimp.add_argument("--csv", type=Path, default=None)

    runp = sub.add_parser("run", help="Estimator × runs on sample (defer_in_kp)")
    runp.add_argument("--runs", type=int, default=3)
    runp.add_argument("--concurrency", type=int, default=4)
    runp.add_argument("--run-id", type=str, default=None)
    runp.add_argument("--work-dir", type=Path, default=None)
    runp.add_argument("--results-dir", type=Path, default=None)
    runp.add_argument("--fake-llm", action="store_true")
    runp.add_argument(
        "--sample-ids",
        type=str,
        default=None,
        help="Comma-separated sample_id subset (selective re-run)",
    )
    runp.add_argument(
        "--min-budget",
        type=float,
        default=None,
        help="Skip tasks with budget_max below this (e.g. 30000)",
    )

    rep = sub.add_parser("report", help="Aggregate report for a run-id")
    rep.add_argument("--run-id", required=True, type=str)
    rep.add_argument("--work-dir", type=Path, default=None)
    rep.add_argument("--results-dir", type=Path, default=None)

    judge = sub.add_parser(
        "kp-judge",
        help="Estimate→render KP→judge scores (eval only; metadata, no raw PD)",
    )
    judge.add_argument(
        "--tz-list",
        type=Path,
        required=True,
        help="Text file with one TZ path per line (or a directory of *.md/*.txt)",
    )
    judge.add_argument("--run-id", type=str, default=None)
    judge.add_argument("--results-dir", type=Path, default=None)
    judge.add_argument("--fake-llm", action="store_true")
    judge.add_argument("--pipeline", choices=("composer", "legacy"), default="composer")

    return parser


def _work(args: argparse.Namespace) -> Path:
    work_dir = getattr(args, "work_dir", None)
    if isinstance(work_dir, Path):
        return work_dir
    return eval_paths.work_dir()


def cmd_estimate(args: argparse.Namespace) -> int:
    settings = get_settings()
    runtime = settings.profile.estimate
    config_dir = Path(runtime.config_dir)
    if not config_dir.is_absolute():
        config_dir = settings.repo_root / config_dir
    cfg = load_estimator_config(config_dir)

    tz_text = args.tz.read_text(encoding="utf-8")
    answers = None
    if args.answers is not None:
        answers = json.loads(args.answers.read_text(encoding="utf-8"))

    if args.fake_llm:
        from dev.eval.fake_llm import make_fake_factory

        factory = make_fake_factory(cfg)
    else:
        factory = _llm_factory(settings)

    deps = EstimatorDeps(
        llm_factory=factory,
        config=cfg,
        runtime=runtime,
        repo_root=settings.repo_root,
    )
    result = estimate(
        tz_text,
        policy=args.policy,
        answers=answers,
        deps=deps,
        pipeline=args.pipeline,
    )
    payload = result.model_dump()

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    if getattr(args, "kp_out", None) is not None and result.kp is not None:
        args.kp_out.parent.mkdir(parents=True, exist_ok=True)
        args.kp_out.write_text(
            json.dumps(result.kp, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    if getattr(args, "kp_text_out", None) is not None and result.kp_text:
        args.kp_text_out.parent.mkdir(parents=True, exist_ok=True)
        args.kp_text_out.write_text(result.kp_text, encoding="utf-8")

    if args.json_stdout:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(_summary_ru(payload, verbose_hours=bool(args.verbose_hours)))

    return 0 if result.error is None and result.status in ("estimated", "declined") else 2


def cmd_kp_judge(args: argparse.Namespace) -> int:
    """Run composer estimate + KP render + judge for a list of TZ files."""
    import datetime as _dt

    from guard.redact import redact_text
    from llm.client import create_task_client

    settings = get_settings()
    setup_logging(settings.profile.log_level)
    runtime = settings.profile.estimate
    config_dir = Path(runtime.config_dir)
    if not config_dir.is_absolute():
        config_dir = settings.repo_root / config_dir
    cfg = load_estimator_config(config_dir)

    if args.fake_llm:
        from dev.eval.fake_llm import make_fake_factory

        factory = make_fake_factory(cfg)
    else:
        factory = _llm_factory(settings)

    deps = EstimatorDeps(
        llm_factory=factory,
        config=cfg,
        runtime=runtime,
        repo_root=settings.repo_root,
    )

    tz_paths = _collect_tz_paths(args.tz_list)
    run_id = args.run_id or _dt.datetime.now(tz=_dt.UTC).strftime(
        "kpj_%Y%m%d_%H%M%S"
    )
    out_root = args.results_dir or (settings.repo_root / "data" / "eval" / "results" / "kp_judge")
    out_dir = out_root / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    summary: list[dict[str, Any]] = []
    for tz_path in tz_paths:
        raw = tz_path.read_text(encoding="utf-8")
        redacted = redact_text(raw).text_redacted
        result = estimate(
            raw,
            policy="defer_in_kp",
            deps=deps,
            pipeline=args.pipeline,
        )
        kp_text = result.kp_text or ""
        scores: dict[str, Any]
        if args.fake_llm:
            scores = {
                "clarity": 4,
                "correspondence": 4,
                "missing_items": 1,
                "comments": ["fake judge"],
            }
        else:
            client = create_task_client("estimate_kp_judge", settings=settings)
            prompt = (
                "ТЗ (redacted):\n"
                + redacted
                + "\n\nКП:\n"
                + kp_text
                + "\n\nReturn JSON scores only."
            )
            resp = client.chat_messages(
                [{"role": "user", "content": prompt}],
                json_mode=True,
            )
            try:
                scores = json.loads(resp.text)
            except json.JSONDecodeError:
                scores = {"error": "invalid_json", "raw_len": len(resp.text)}

        row = {
            "tz_file": str(tz_path),
            "tz_chars": len(raw),
            "status": result.status,
            "pipeline": result.pipeline,
            "project_type": (result.profile.derived.project_type if result.profile else None),
            "price_ru": (result.estimate or {}).get("price_ru"),
            "term_ru": (result.estimate or {}).get("term_ru"),
            "kp_chars": len(kp_text),
            "scores": scores,
            "flags": list(result.flags),
        }
        summary.append(row)
        stem = tz_path.stem
        (out_dir / f"{stem}_scores.json").write_text(
            json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if kp_text:
            (out_dir / f"{stem}_kp.txt").write_text(kp_text, encoding="utf-8")

    summary_payload = {"run_id": run_id, "n": len(summary), "items": summary}
    (out_dir / "summary.json").write_text(
        json.dumps(summary_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"kp_judge run_id={run_id} n={len(summary)} out={out_dir}")
    return 0 if summary else 1


def _collect_tz_paths(path: Path) -> list[Path]:
    if path.is_dir():
        nested = sorted(path.glob("*/tz.md")) + sorted(path.glob("*/tz.txt"))
        if nested:
            return nested
        files = [
            p
            for p in sorted(list(path.glob("*.md")) + list(path.glob("*.txt")))
            if p.name.lower() != "readme.md"
        ]
        return files
    if path.is_file():
        # Manifest of paths (one per line) vs a single TZ file
        text = path.read_text(encoding="utf-8")
        lines = [
            ln.strip()
            for ln in text.splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        looked_up: list[Path] = []
        for ln in lines:
            p = Path(ln)
            if not p.is_absolute():
                p = (path.parent / p).resolve() if not p.exists() else p.resolve()
            if p.is_file() and p != path.resolve():
                looked_up.append(p)
        if looked_up:
            return looked_up
        return [path]
    return []


def cmd_sample(args: argparse.Namespace) -> int:
    settings = get_settings()
    work = _work(args)
    csv_path = args.csv or eval_paths.csv_path(settings)
    counts = build_sample(
        profiles_path=work / "profiles_all.jsonl",
        csv_path=csv_path,
        out_path=work / "sample.jsonl",
        n=args.n,
        seed=args.seed,
    )
    total = sum(counts.values())
    print(f"sample={work / 'sample.jsonl'} n={total} by_category={counts}")
    return 0 if total else 1


def cmd_prelabel(args: argparse.Namespace) -> int:
    settings = get_settings()
    setup_logging(settings.profile.log_level)
    work = _work(args)
    cfg, _, _ = load_estimator_bundle(settings)
    if args.fake_llm:
        from dev.eval.fake_llm import make_fake_factory

        factory = make_fake_factory(cfg)
    else:
        factory = _llm_factory(settings)
    stats = run_prelabel(
        sample_path=work / "sample.jsonl",
        out_path=work / "labels_prelabel.jsonl",
        cfg=cfg,
        llm_factory=factory,
        concurrency=args.concurrency,
    )
    print(f"prelabel={work / 'labels_prelabel.jsonl'} {stats}")
    return 0 if stats["fail"] == 0 or stats["ok"] > 0 else 1


def cmd_review_export(args: argparse.Namespace) -> int:
    settings = get_settings()
    work = _work(args)
    cfg, _, _ = load_estimator_bundle(settings)
    n = review_export(
        sample_path=work / "sample.jsonl",
        prelabel_path=work / "labels_prelabel.jsonl",
        out_csv=work / "labels_review.csv",
        values_md=work / "labels_review_values.md",
        cfg=cfg,
    )
    print(
        f"review_csv={work / 'labels_review.csv'} values={work / 'labels_review_values.md'} n={n}"
    )
    return 0 if n else 1


def cmd_review_import(args: argparse.Namespace) -> int:
    settings = get_settings()
    work = _work(args)
    cfg, _, _ = load_estimator_bundle(settings)
    csv_path = args.csv or (work / "labels_review.csv")
    stats = review_import(
        review_csv=csv_path,
        prelabel_path=work / "labels_prelabel.jsonl",
        out_frozen=work / "labels_frozen.jsonl",
        cfg=cfg,
    )
    print(f"frozen={work / 'labels_frozen.jsonl'} {stats}")
    return 0 if stats.get("errors", 0) == 0 else 1


def cmd_run(args: argparse.Namespace) -> int:
    settings = get_settings()
    setup_logging(settings.profile.log_level)
    work = _work(args)
    results = args.results_dir or eval_paths.results_dir(settings)
    run_id = args.run_id or new_run_id()
    run_dir = results / run_id
    cfg, runtime, repo_root = load_estimator_bundle(settings)
    if args.fake_llm:
        from dev.eval.fake_llm import make_fake_factory

        factory = make_fake_factory(cfg)
    else:
        factory = _llm_factory(settings)
    frozen = work / "labels_frozen.jsonl"
    sample_ids: set[int] | None = None
    if args.sample_ids:
        sample_ids = {int(x.strip()) for x in args.sample_ids.split(",") if x.strip()}
    stats = run_eval(
        sample_path=work / "sample.jsonl",
        frozen_path=frozen if frozen.is_file() else None,
        run_dir=run_dir,
        cfg=cfg,
        runtime=runtime,
        llm_factory=factory,
        repo_root=repo_root,
        runs=args.runs,
        concurrency=args.concurrency,
        sample_ids=sample_ids,
        min_budget=args.min_budget,
    )
    print(f"run_id={run_id} dir={run_dir} {stats}")
    return 0 if stats["fail"] == 0 or stats["ok"] > 0 else 1


def cmd_report(args: argparse.Namespace) -> int:
    settings = get_settings()
    work = _work(args)
    results = args.results_dir or eval_paths.results_dir(settings)
    run_dir = results / args.run_id
    cfg, _, _ = load_estimator_bundle(settings)
    frozen = work / "labels_frozen.jsonl"
    path = write_report(
        run_dir=run_dir,
        cfg=cfg,
        frozen_path=frozen if frozen.is_file() else None,
    )
    print(f"report={path}")
    return 0


def _summary_ru(data: dict[str, Any], *, verbose_hours: bool = False) -> str:
    lines: list[str] = []
    status = data.get("status")
    lines.append(f"Статус: {status}")
    lines.append(f"Pipeline: {data.get('pipeline') or '—'}")
    if data.get("decline_reason"):
        lines.append(f"Причина отказа: {data['decline_reason']}")
    if data.get("error"):
        lines.append(f"Ошибка: {data['error']}")
    profile = data.get("profile") or {}
    derived = profile.get("derived") or {}
    facts = profile.get("facts") or {}
    tt = facts.get("task_types") or {}
    lines.append(f"Gate: {derived.get('gate')}")
    ptype = derived.get("project_type") or tt.get("primary")
    lines.append(f"Тип: {ptype}")
    lines.append(
        "Derived: "
        f"pd={derived.get('pd_level')}, load={derived.get('load_level')}, "
        f"deploy={derived.get('deployment')}, accuracy={derived.get('accuracy_tier')}, "
        f"latency={derived.get('latency_tier')}, ui={derived.get('interface_final')}, "
        f"tier={derived.get('complexity_tier')}, kp_mode={derived.get('kp_mode')}"
    )
    units = data.get("units") or []
    if units:
        lines.append(f"Юнитов: {len(units)}")
        if verbose_hours:
            for u in (data.get("estimate") or {}).get("units") or []:
                hrs = u.get("hours") or [0, 0]
                lines.append(
                    f"  {u.get('key')}: {hrs[0]}–{hrs[1]} ч · {u.get('rate_class')}"
                )
    est = data.get("estimate") or {}
    for block in est.get("blocks") or []:
        hrs = block.get("hours") or [0, 0]
        item_keys = ", ".join(i.get("key", "") for i in (block.get("items") or []))
        lines.append(f"  Блок {block.get('kind')}: {hrs[0]}–{hrs[1]} ч [{item_keys}]")
    if est:
        if est.get("price_ru") or est.get("term_ru"):
            lines.append(
                f"КП: {est.get('price_ru') or '—'}; срок {est.get('term_ru') or '—'}"
            )
        th = est.get("total_h") or [0, 0]
        price = est.get("price") or [0, 0]
        weeks = est.get("weeks") or [0, 0]
        if verbose_hours or not est.get("price_ru"):
            lines.append(
                f"Итого: {th[0]}–{th[1]} ч; {price[0]}–{price[1]} ₽; "
                f"{weeks[0]}–{weeks[1]} нед."
            )
        if est.get("price_mid_raw") is not None:
            lines.append(f"price_mid_raw: {est['price_mid_raw']}")
    for s in data.get("stack") or []:
        opts = " / ".join(o.get("title_ru", "") for o in (s.get("options") or []))
        lines.append(f"Стек {s.get('block_kind')}/{s.get('item_key')}: {opts}")
    qs = list(data.get("questions") or []) + list(data.get("open_questions") or [])
    for q in qs:
        lines.append(f"Вопрос ({q.get('impact_pct')}%): {q.get('text_ru')}")
    if data.get("flags"):
        lines.append("Флаги: " + ", ".join(data["flags"]))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    dispatch = {
        "estimate": cmd_estimate,
        "sample": cmd_sample,
        "prelabel": cmd_prelabel,
        "review-export": cmd_review_export,
        "review-import": cmd_review_import,
        "run": cmd_run,
        "report": cmd_report,
        "kp-judge": cmd_kp_judge,
    }
    fn = dispatch.get(args.cmd)
    if fn is None:
        parser.error(f"unknown command {args.cmd}")
        return 2
    return fn(args)


if __name__ == "__main__":
    sys.exit(main())
