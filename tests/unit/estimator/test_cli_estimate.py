"""[S2a-CLI] `python -m dev.eval estimate` exit codes and JSON shape with --fake-llm."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TZ = REPO / "tests" / "fixtures" / "estimator" / "tz" / "f1_sentiment.txt"


def _run_estimate(*extra: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO / "src") + (
        f":{env['PYTHONPATH']}" if env.get("PYTHONPATH") else ""
    )
    return subprocess.run(
        ["uv", "run", "--locked", "python", "-m", "dev.eval", "estimate", *extra],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_estimate_fake_json(tmp_path: Path) -> None:
    out = tmp_path / "out.json"
    proc = _run_estimate(
        "--tz",
        str(TZ),
        "--fake-llm",
        "--out",
        str(out),
        "--json-stdout",
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["status"] in ("estimated", "declined")
    assert "meta" in data
    assert out.is_file()
    disk = json.loads(out.read_text(encoding="utf-8"))
    assert disk["status"] == data["status"]


def test_cli_estimate_empty_tz(tmp_path: Path) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_text("", encoding="utf-8")
    proc = _run_estimate("--tz", str(empty), "--fake-llm", "--json-stdout")
    # empty ТЗ sets result.error → CLI exit 2 (non-success path)
    assert proc.returncode == 2, proc.stderr
    data = json.loads(proc.stdout)
    assert data["status"] == "declined"
    assert data.get("error") == "empty"
    assert "empty_tz" in (data.get("flags") or [])
