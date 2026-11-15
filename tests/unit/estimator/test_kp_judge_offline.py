"""[S2a_v2-JUDGE] Offline kp-judge fake-llm + judge payload excludes hours/analogs."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from core.settings import EstimateConfig
from estimator.config import load_estimator_config
from estimator.pipeline import EstimatorDeps, estimate
from guard.redact import redact_text
from tests.unit.estimator.canned_llm import make_scenario_factory

REPO = Path(__file__).resolve().parents[3]
KP_SAMPLES = REPO / "tests" / "fixtures" / "estimator" / "kp_samples"


def _build_judge_prompt(tz_raw: str, kp_text: str) -> str:
    """Mirror of live judge prompt in `dev.eval` kp-judge (TZ + KP only)."""
    redacted = redact_text(tz_raw).text_redacted
    return (
        "ТЗ (redacted):\n"
        + redacted
        + "\n\nКП:\n"
        + kp_text
        + "\n\nReturn JSON scores only."
    )


def test_judge_prompt_excludes_hours_and_analogs() -> None:
    cfg = load_estimator_config(REPO / "config")
    runtime = EstimateConfig(
        votes=1,
        pipeline="composer",
        max_tz_chars=12000,
        max_parallel_items=6,
    )
    tz = (KP_SAMPLES / "a" / "tz.md").read_text(encoding="utf-8")
    factory = make_scenario_factory("composer_chat", cfg)
    deps = EstimatorDeps(
        llm_factory=factory,
        config=cfg,
        runtime=runtime,
        analogs_index=None,
        repo_root=REPO,
    )
    result = estimate(tz, policy="defer_in_kp", deps=deps)
    assert result.status == "estimated"
    assert result.kp_text
    prompt = _build_judge_prompt(tz, result.kp_text)
    forbidden = (
        "total_h",
        "rate_class",
        "stages_internal",
        "median_budget",
        "analog_check",
        "n_similar",
        "docs/output.csv",
    )
    low = prompt.lower()
    for token in forbidden:
        assert token.lower() not in low
    assert "КП:" in prompt


def test_kp_judge_cli_fake_llm(tmp_path: Path) -> None:
    out = tmp_path / "kp_judge"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO / "src") + (
        f":{env['PYTHONPATH']}" if env.get("PYTHONPATH") else ""
    )
    proc = subprocess.run(
        [
            "uv",
            "run",
            "--locked",
            "python",
            "-m",
            "dev.eval",
            "kp-judge",
            "--tz-list",
            str(KP_SAMPLES),
            "--fake-llm",
            "--pipeline",
            "composer",
            "--run-id",
            "offline_test",
            "--results-dir",
            str(out),
        ],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    summary_path = out / "offline_test" / "summary.json"
    assert summary_path.is_file()
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["n"] == 3
    assert len(summary["items"]) == 3
    for item in summary["items"]:
        scores = item["scores"]
        assert "clarity" in scores
        assert "correspondence" in scores
        assert "missing_items" in scores
        assert "comments" in scores
        raw = json.dumps(item, ensure_ascii=False)
        assert "stages_internal" not in raw
        assert "median_budget_max" not in raw
