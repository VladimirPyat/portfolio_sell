"""Run estimate_prelabel on sample → labels_prelabel.jsonl (resumable)."""

from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock
from typing import Any

from estimator.config import EstimatorConfig
from estimator.profile_rules import derive_profile
from estimator.steps import LlmFactory, StepError, run_profile_step
from guard.redact import redact_text

log = logging.getLogger(__name__)


def _load_done(path: Path) -> set[int]:
    done: set[int] = set()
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
            sid = data.get("sample_id")
            if sid is not None and data.get("ok"):
                done.add(int(sid))
    return done


def _append(path: Path, obj: dict[str, Any], lock: Lock) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with lock:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(obj, ensure_ascii=False) + "\n")


def run_prelabel(
    *,
    sample_path: Path,
    out_path: Path,
    cfg: EstimatorConfig,
    llm_factory: LlmFactory,
    concurrency: int = 4,
) -> dict[str, int]:
    samples: list[dict[str, Any]] = []
    with sample_path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            samples.append(json.loads(line))

    done = _load_done(out_path)
    todo = [s for s in samples if int(s["sample_id"]) not in done]
    lock = Lock()
    ok = 0
    fail = 0
    tokens = 0
    t0 = time.perf_counter()

    def one(sample: dict[str, Any]) -> None:
        nonlocal ok, fail, tokens
        sid = int(sample["sample_id"])
        text = str(sample.get("description_redacted") or "")
        # safety: redact again
        text = redact_text(text).text_redacted
        try:
            client = llm_factory("estimate_prelabel")
            facts, meta = run_profile_step(text, client=client, cfg=cfg, votes=1)
            profile = derive_profile(
                facts, cfg, prompt_version=meta.prompt_version, model=meta.model
            )
            tok = int(meta.tokens or 0)
            _append(
                out_path,
                {
                    "sample_id": sid,
                    "project_id": sample.get("project_id"),
                    "ok": True,
                    "profile": profile.model_dump(),
                    "tokens": tok,
                    "model": meta.model,
                    "prompt_version": meta.prompt_version,
                },
                lock,
            )
            with lock:
                ok += 1
                tokens += tok
            log.info("prelabel_ok sample_id=%s tokens=%s", sid, tok)
        except StepError as exc:
            _append(
                out_path,
                {"sample_id": sid, "ok": False, "error": exc.code},
                lock,
            )
            with lock:
                fail += 1
            log.warning("prelabel_fail sample_id=%s error=%s", sid, exc.code)
        except Exception as exc:  # noqa: BLE001
            _append(
                out_path,
                {"sample_id": sid, "ok": False, "error": type(exc).__name__},
                lock,
            )
            with lock:
                fail += 1
            log.warning("prelabel_fail sample_id=%s error=%s", sid, type(exc).__name__)

    if todo:
        with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
            futs = [pool.submit(one, s) for s in todo]
            for fut in as_completed(futs):
                fut.result()

    return {
        "ok": ok,
        "fail": fail,
        "skipped": len(done),
        "tokens": tokens,
        "duration_s": int(time.perf_counter() - t0),
    }
