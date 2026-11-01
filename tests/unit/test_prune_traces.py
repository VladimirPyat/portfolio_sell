"""prune_traces.py on tmp_path: dry run by default, `--apply` scoped to old kb_miss files."""

from __future__ import annotations

import importlib.util
from datetime import date, datetime, timedelta
from pathlib import Path
from types import ModuleType

import pytest

from core.settings import Settings
from tests.chat_support import REPO

SCRIPT = REPO / "scripts" / "maintenance" / "prune_traces.py"


def _module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("prune_traces_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tree(root: Path, today: date) -> dict[str, Path]:
    miss = root / "kb_miss"
    miss.mkdir(parents=True)
    files = {
        "old": miss / f"{(today - timedelta(days=45)).isoformat()}.jsonl",
        "edge_old": miss / f"{(today - timedelta(days=31)).isoformat()}.jsonl",
        "edge_keep": miss / f"{(today - timedelta(days=30)).isoformat()}.jsonl",
        "fresh": miss / f"{today.isoformat()}.jsonl",
        "other_name": miss / "notes.txt",
        "bad_date": miss / "2026-13-45.jsonl",
        "outside": root / f"{(today - timedelta(days=400)).isoformat()}.jsonl",
    }
    other_dir = root / "other"
    other_dir.mkdir()
    files["other_dir"] = other_dir / f"{(today - timedelta(days=400)).isoformat()}.jsonl"
    for path in files.values():
        path.write_text("{}\n", encoding="utf-8")
    return files


def _today() -> date:
    return datetime.now(Settings(_env_file=None).day_timezone).date()  # type: ignore[call-arg]


def test_default_retention_is_config_30_days() -> None:
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.profile.traces.retention_days == 30


def test_dry_run_lists_and_deletes_nothing(tmp_path: Path,
                                           capsys: pytest.CaptureFixture[str]) -> None:
    files = _tree(tmp_path, _today())
    assert _module().main(["--dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert str(files["old"]) in out and str(files["edge_old"]) in out
    assert str(files["edge_keep"]) not in out and str(files["fresh"]) not in out
    assert "dry-run: 2 file(s)" in out
    assert all(p.exists() for p in files.values())


def test_apply_deletes_only_expired_kb_miss(tmp_path: Path,
                                            capsys: pytest.CaptureFixture[str]) -> None:
    files = _tree(tmp_path, _today())
    assert _module().main(["--dir", str(tmp_path), "--apply"]) == 0
    assert not files["old"].exists() and not files["edge_old"].exists()
    for key in ("edge_keep", "fresh", "other_name", "bad_date", "outside", "other_dir"):
        assert files[key].exists(), key
    assert "apply: 2 file(s)" in capsys.readouterr().out


def test_retention_override(tmp_path: Path) -> None:
    today = _today()
    files = _tree(tmp_path, today)
    found = _module().find_expired(tmp_path, 60, today)
    assert found == []
    found = _module().find_expired(tmp_path, 1, today)
    assert files["fresh"] not in found and files["edge_keep"] in found


def test_missing_dir_is_noop(tmp_path: Path) -> None:
    assert _module().find_expired(tmp_path / "nope", 30, _today()) == []


def test_bad_retention_rejected(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        _module().main(["--dir", str(tmp_path), "--retention-days", "0"])
