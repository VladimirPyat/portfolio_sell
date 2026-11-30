"""CORE-001: backend and RU lead secret env files reject symlink / loose permissions."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from core.secret_file import SecretFileError, allow_insecure_secret_file, assert_secret_file_safe
from lead_handler.envfile import EnvFileError, load_environment


def _write_mode(path: Path, text: str, mode: int) -> Path:
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)
    return path


def test_allow_insecure_follows_app_env_and_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ALLOW_INSECURE_ENV_FILE", raising=False)
    assert allow_insecure_secret_file(process_env={"APP_ENV": "dev"}) is True
    assert allow_insecure_secret_file(process_env={"APP_ENV": "prod"}) is False
    assert allow_insecure_secret_file(
        process_env={"APP_ENV": "prod", "ALLOW_INSECURE_ENV_FILE": "1"}
    ) is True


def test_assert_rejects_group_readable(tmp_path: Path) -> None:
    path = _write_mode(tmp_path / "secrets.env", "K=v\n", 0o640)
    with pytest.raises(SecretFileError) as exc:
        assert_secret_file_safe(path, allow_insecure=False)
    assert exc.value.reason == "permissions"
    assert "K=v" not in str(exc.value)
    assert_secret_file_safe(path, allow_insecure=True)


def test_assert_rejects_symlink(tmp_path: Path) -> None:
    target = _write_mode(tmp_path / "real.env", "K=secret-value\n", 0o600)
    link = tmp_path / "link.env"
    link.symlink_to(target)
    with pytest.raises(SecretFileError) as exc:
        assert_secret_file_safe(link, allow_insecure=False)
    assert exc.value.reason == "symlink"
    assert "secret-value" not in str(exc.value)


def test_assert_accepts_owner_only(tmp_path: Path) -> None:
    path = _write_mode(tmp_path / "ok.env", "K=v\n", 0o600)
    assert_secret_file_safe(path, allow_insecure=False)


def test_lead_env_rejects_world_readable_in_prod(tmp_path: Path) -> None:
    conf = _write_mode(tmp_path / "lead.conf", "LEAD_MAIL_TO=a@b.test\n", 0o644)
    with pytest.raises(EnvFileError) as exc:
        load_environment(tmp_path, {"APP_ENV": "prod", "LEAD_ENV_FILE": str(conf)})
    assert exc.value.reason == "permissions"
    assert "a@b.test" not in str(exc.value)


def test_lead_env_dev_allows_insecure_with_status(tmp_path: Path) -> None:
    conf = _write_mode(tmp_path / "lead.conf", "LEAD_MAIL_TO=a@b.test\n", 0o644)
    snap = load_environment(tmp_path, {"APP_ENV": "dev", "LEAD_ENV_FILE": str(conf)})
    assert snap.file_status.startswith("loaded_insecure:")
    assert snap.values["LEAD_MAIL_TO"] == "a@b.test"


def test_lead_env_missing_ok_process_only(tmp_path: Path) -> None:
    snap = load_environment(
        tmp_path,
        {"APP_ENV": "prod", "LEAD_ENV_FILE": str(tmp_path / "absent.env"), "X": "1"},
    )
    assert snap.file_status == "missing"
    assert snap.values["X"] == "1"
