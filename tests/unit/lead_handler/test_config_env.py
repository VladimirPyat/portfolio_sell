"""Config profiles, `LEAD_<KEY>` overrides, env file vs process env, missing secrets."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from lead_handler.app import create_app
from lead_handler.config import KEY_TYPES, ConfigError, load_config
from lead_handler.envfile import load_environment, parse_env_text

from .helpers import (
    FAKE_ENV,
    FAKE_PASSWORD,
    REAL_CONFIG,
    Clock,
    FakeSender,
    make_app,
    make_app_dir,
    meta_lines,
    post,
    valid_form,
)

CONTRACT_KEYS = {
    "smtp_host", "smtp_port", "smtp_timeout_s", "limit_per_day", "min_fill_seconds",
    "max_form_age_hours", "spool_retention_days", "spool_max_files", "flush_batch",
    "allowed_origins", "site_origin", "require_https", "name_max", "message_max",
    "contact_max", "email_max", "phone_digits_min", "phone_digits_max", "state_dir",
    "log_level",
}

LEAD_ENV_KEYS = ("APP_ENV", "LEAD_SMTP_USER", "LEAD_SMTP_PASSWORD", "LEAD_MAIL_TO",
                 "LEAD_ENV_FILE", "LEAD_LIMIT_PER_DAY")


@pytest.fixture()
def app_dir(tmp_path: Path) -> Path:
    return make_app_dir(tmp_path)


@pytest.fixture()
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for key in LEAD_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


def _write_fake_conf(path: Path, values: dict[str, str], *, mode: int = 0o600) -> Path:
    path.write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")
    os.chmod(path, mode)
    return path


def test_tracked_config_has_contract_keys_in_both_profiles() -> None:
    data = json.loads(REAL_CONFIG.read_text(encoding="utf-8"))
    for profile in ("dev", "prod"):
        assert CONTRACT_KEYS <= set(data[profile]), profile
        assert set(data[profile]) == set(KEY_TYPES)
    dev, prod = data["dev"], data["prod"]
    assert dev["require_https"] is False and prod["require_https"] is True
    assert dev["allowed_origins"] == ["http://127.0.0.1:5500", "http://localhost:5500"]
    assert prod["site_origin"].startswith("https://")
    for profile in (dev, prod):
        assert profile["limit_per_day"] == 3
        assert profile["spool_retention_days"] == 14
        assert profile["spool_max_files"] == 100
        assert profile["smtp_port"] == 465


def test_profiles_selected_by_app_env(app_dir: Path) -> None:
    dev = load_config(app_dir, {})
    assert dev.profile == "dev" and not dev.is_prod
    prod = load_config(app_dir, {"APP_ENV": "prod"})
    assert prod.is_prod and prod.require_https
    assert dev.state_dir == app_dir / "state"


def test_invalid_app_env_rejected(app_dir: Path) -> None:
    with pytest.raises(ConfigError) as exc:
        load_config(app_dir, {"APP_ENV": "staging"})
    assert exc.value.key == "APP_ENV"
    app, sender, clock = make_app(app_dir, env_overrides={"APP_ENV": "staging"})
    resp = post(app, valid_form(clock))
    assert resp.status == 503
    assert resp.json["error"] == "unavailable"
    assert sender.calls == 0


@pytest.mark.parametrize(
    ("key", "raw", "expected"),
    [
        ("LEAD_LIMIT_PER_DAY", "5", 5),
        ("LEAD_REQUIRE_HTTPS", "false", False),
        ("LEAD_SMTP_PORT", " 587 ", 587),
        ("LEAD_ALLOWED_ORIGINS", "http://a.test, http://b.test", ("http://a.test", "http://b.test")),
    ],
)
def test_override_type_coercion(key: str, raw: str, expected: object, app_dir: Path) -> None:
    cfg = load_config(app_dir, {key: raw})
    attr = key.removeprefix("LEAD_").lower()
    assert getattr(cfg, attr) == expected
    assert type(getattr(cfg, attr)) is type(expected)


def test_bad_override_rejected_without_echoing_value(app_dir: Path) -> None:
    with pytest.raises(ConfigError) as exc:
        load_config(app_dir, {"LEAD_LIMIT_PER_DAY": "secret-ish-abc"})
    assert exc.value.key == "limit_per_day"
    assert "secret-ish-abc" not in str(exc.value)


def test_parse_env_text() -> None:
    text = "# comment\n\nexport A=1\nB = 'two'\nC=\"three\"\nnot a line\nD=\n"
    assert parse_env_text(text) == {"A": "1", "B": "two", "C": "three", "D": ""}


def test_process_env_beats_env_file(tmp_path: Path, app_dir: Path) -> None:
    conf = _write_fake_conf(tmp_path / "lead_fake.conf", {
        "LEAD_MAIL_TO": "file@example.test",
        "LEAD_SMTP_USER": "file-user@example.test",
    })
    snap = load_environment(app_dir, {
        "LEAD_ENV_FILE": str(conf),
        "LEAD_MAIL_TO": "process@example.test",
    })
    assert snap.file_status == "loaded"
    assert snap.file_path == conf
    assert snap.values["LEAD_MAIL_TO"] == "process@example.test"
    assert snap.values["LEAD_SMTP_USER"] == "file-user@example.test"


def test_env_file_missing_status(tmp_path: Path, app_dir: Path) -> None:
    snap = load_environment(app_dir, {"LEAD_ENV_FILE": str(tmp_path / "absent.conf")})
    assert snap.file_status == "missing"
    assert "LEAD_SMTP_PASSWORD" not in snap.values


def test_create_app_reads_env_file_and_process_env(
    tmp_path: Path, app_dir: Path, clean_env: pytest.MonkeyPatch
) -> None:
    conf = _write_fake_conf(tmp_path / "lead_fake.conf", {
        **FAKE_ENV, "LEAD_LIMIT_PER_DAY": "2", "LEAD_MAIL_TO": "file@example.test",
    })
    clean_env.setenv("LEAD_ENV_FILE", str(conf))
    clean_env.setenv("LEAD_MAIL_TO", "process@example.test")
    sender = FakeSender()
    app = create_app(app_dir, sender_factory=sender.factory)
    assert app.config is not None
    assert app.config.limit_per_day == 2
    assert post(app, valid_form(Clock(app.clock()))).status == 200
    assert sender.messages[0]["To"] == "process@example.test"


def test_env_file_override_of_config_key(
    tmp_path: Path, app_dir: Path, clean_env: pytest.MonkeyPatch
) -> None:
    conf = _write_fake_conf(tmp_path / "lead_fake.conf", {**FAKE_ENV, "LEAD_LIMIT_PER_DAY": "7"})
    clean_env.setenv("LEAD_ENV_FILE", str(conf))
    clean_env.setenv("LEAD_LIMIT_PER_DAY", "4")
    app = create_app(app_dir, sender_factory=FakeSender().factory)
    assert app.config is not None
    assert app.config.limit_per_day == 4


@pytest.mark.parametrize("missing", ["LEAD_SMTP_PASSWORD", "LEAD_SMTP_USER", "LEAD_MAIL_TO"])
def test_missing_required_key_unavailable(missing: str, app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir, env_overrides={missing: None})
    resp = post(app, valid_form(clock))
    assert resp.status == 503
    assert resp.json == {"ok": False, "error": "unavailable"}
    assert sender.calls == 0
    (line,) = meta_lines(app_dir)
    assert line["event"] == "unavailable"
    assert line["reason"] == "config_missing"
    assert line["keys"] == [missing]


def test_blank_password_counts_as_missing(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir, env_overrides={"LEAD_SMTP_PASSWORD": "   "})
    assert post(app, valid_form(clock)).status == 503
    assert meta_lines(app_dir)[-1]["keys"] == ["LEAD_SMTP_PASSWORD"]


def test_config_missing_log_has_no_values(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir, env_overrides={"LEAD_MAIL_TO": None})
    post(app, valid_form(clock))
    raw = (app_dir / "state" / "meta.log").read_text(encoding="utf-8")
    assert FAKE_PASSWORD not in raw
    assert FAKE_ENV["LEAD_SMTP_USER"] not in raw
