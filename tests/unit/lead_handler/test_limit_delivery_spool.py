"""Daily IP-hash limit, email delivery, spool / retry / expiry / cap."""

from __future__ import annotations

import os
import smtplib
import stat
from datetime import timedelta
from pathlib import Path

import pytest

from lead_handler.config import load_config
from lead_handler.delivery import flush_spool
from lead_handler.ids import new_lead_id
from lead_handler.log import MetaLog
from lead_handler.spool import Spool
from lead_handler.validate import Lead

from .helpers import (
    CLIENT_IP,
    FAKE_ENV,
    LEAD_ID_RE,
    Clock,
    FakeSender,
    events,
    make_app,
    make_app_dir,
    meta_lines,
    non_spool_state_files,
    post,
    smtp_down,
    spool_files,
    state_dir,
    valid_form,
)


@pytest.fixture()
def app_dir(tmp_path: Path) -> Path:
    return make_app_dir(tmp_path)


def _mode(path: Path) -> int:
    return stat.S_IMODE(os.stat(path).st_mode)


# --- limit ----------------------------------------------------------------------------


def test_three_per_ip_then_limit(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    for _ in range(3):
        assert post(app, valid_form(clock)).json["ok"] is True
    resp = post(app, valid_form(clock))
    assert resp.status == 429
    assert resp.json == {"ok": False, "error": "limit"}
    assert sender.calls == 3
    # Another IP is unaffected.
    assert post(app, valid_form(clock), ip="198.51.100.9").status == 200


def test_limit_from_config_override_coerced(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir, env_overrides={"LEAD_LIMIT_PER_DAY": "5"})
    assert app.config is not None
    assert app.config.limit_per_day == 5
    assert isinstance(app.config.limit_per_day, int)
    statuses = [post(app, valid_form(clock)).status for _ in range(6)]
    assert statuses == [200] * 5 + [429]


def test_limit_resets_next_day_and_old_files_deleted(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    for _ in range(3):
        post(app, valid_form(clock))
    assert post(app, valid_form(clock)).status == 429
    rl = state_dir(app_dir) / "ratelimit"
    day1 = {p.name for p in rl.iterdir()}
    assert {"salt-20261031", "counts-20261031.json"} <= day1

    clock.advance(days=1)
    for _ in range(3):
        assert post(app, valid_form(clock)).status == 200
    assert post(app, valid_form(clock)).status == 429
    day2 = {p.name for p in rl.iterdir()}
    assert "salt-20261031" not in day2
    assert "counts-20261031.json" not in day2
    assert {"salt-20261101", "counts-20261101.json"} <= day2


def test_salt_differs_per_day(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    post(app, valid_form(clock))
    rl = state_dir(app_dir) / "ratelimit"
    salt1 = (rl / "salt-20261031").read_text()
    clock.advance(days=1)
    post(app, valid_form(clock))
    salt2 = (rl / "salt-20261101").read_text()
    assert salt1 != salt2
    assert len(salt1) >= 32


@pytest.mark.parametrize("ip", [CLIENT_IP, "2001:db8::77"])
def test_raw_ip_never_in_state_files(ip: str, app_dir: Path) -> None:
    app, _, clock = make_app(app_dir, sender=smtp_down())
    for _ in range(4):
        post(app, valid_form(clock), ip=ip)
    files = [p for p in state_dir(app_dir).rglob("*") if p.is_file()]
    assert files
    for path in files:
        assert ip.encode() not in path.read_bytes(), path.name
    rl = state_dir(app_dir) / "ratelimit"
    assert _mode(rl) == 0o700
    for path in rl.iterdir():
        if path.name.startswith(("salt-", "counts-")):
            assert _mode(path) == 0o600


# --- delivery -------------------------------------------------------------------------


def test_success_sent_message(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    resp = post(app, valid_form(clock, email="client@example.com", name="Тест"))
    lead_id = resp.json["lead_id"]
    assert LEAD_ID_RE.match(lead_id)
    assert lead_id.startswith("261031-")
    (msg,) = sender.messages
    assert msg["Subject"] == f"Заявка #{lead_id} с сайта"
    assert msg["From"] == FAKE_ENV["LEAD_SMTP_USER"]
    assert msg["To"] == FAKE_ENV["LEAD_MAIL_TO"]
    assert msg["Reply-To"] == "client@example.com"
    body = msg.get_content()
    assert "Телефон: +79991234567" in body
    assert "Email: client@example.com" in body
    assert "Имя: Тест" in body
    assert "Получено:" in body
    assert msg.get_content_charset() == "utf-8"
    assert spool_files(app_dir) == []
    assert events(app_dir) == ["sent"]
    assert meta_lines(app_dir)[0]["lead_id"] == lead_id


def test_no_reply_to_without_email(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    post(app, valid_form(clock, telegram="@fake_client"))
    (msg,) = sender.messages
    assert msg["Reply-To"] is None
    assert "Telegram: @fake_client" in msg.get_content()


def test_subject_has_no_pd(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    post(app, valid_form(clock, email="client@example.com", name="Иван"))
    subject = sender.messages[0]["Subject"]
    for value in ("999", "client", "Иван"):
        assert value not in subject


# --- spool ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "error",
    [smtplib.SMTPAuthenticationError(535, b"bad"), ConnectionRefusedError(), TimeoutError()],
    ids=["auth", "refused", "timeout"],
)
def test_smtp_error_spools_and_answers_ok(error: BaseException, app_dir: Path) -> None:
    app, _, clock = make_app(app_dir, sender=FakeSender(fail=error))
    resp = post(app, valid_form(clock, email="client@example.com"))
    assert resp.status == 200
    lead_id = resp.json["lead_id"]
    (spooled,) = spool_files(app_dir)
    assert spooled.name == f"{lead_id}.json"
    assert _mode(spooled) == 0o600
    assert _mode(spooled.parent) == 0o700
    assert _mode(state_dir(app_dir)) == 0o700
    last = meta_lines(app_dir)[-1]
    assert last["event"] == "spooled"
    assert last["smtp_error"] == type(error).__name__


def test_next_post_flushes_and_deletes(app_dir: Path) -> None:
    down = smtp_down()
    app, _, clock = make_app(app_dir, sender=down)
    first = post(app, valid_form(clock)).json["lead_id"]
    assert len(spool_files(app_dir)) == 1

    down.fail = None
    clock.advance(minutes=5)
    second = post(app, valid_form(clock), ip="198.51.100.1").json["lead_id"]
    assert spool_files(app_dir) == []
    subjects = [m["Subject"] for m in down.messages]
    assert subjects == [f"Заявка #{first} с сайта", f"Заявка #{second} с сайта"]
    assert events(app_dir)[-2:] == ["retry_sent", "sent"]


def test_flush_failure_spools_new_lead_without_second_attempt(app_dir: Path) -> None:
    down = smtp_down()
    app, _, clock = make_app(app_dir, sender=down)
    post(app, valid_form(clock))
    calls_before = down.calls
    post(app, valid_form(clock))
    # One failed retry, then the new lead goes straight to the spool (no second timeout).
    assert down.calls == calls_before + 1
    assert len(spool_files(app_dir)) == 2
    assert events(app_dir)[-2:] == ["retry_failed", "spooled"]


def test_flush_batch_bounded(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    assert app.config is not None
    spool = Spool(app.config.spool_dir)
    for _ in range(7):
        spool.put(new_lead_id(clock.now), clock.now, Lead(phone="+79991234567"))
    post(app, valid_form(clock))
    assert len(spool_files(app_dir)) == 2
    assert events(app_dir).count("retry_sent") == 5
    assert sender.calls == 6


def test_flush_spool_cli_path_sends_all_and_deletes(app_dir: Path) -> None:
    clock = Clock()
    cfg = load_config(app_dir, FAKE_ENV)
    spool = Spool(cfg.spool_dir)
    ids = [new_lead_id(clock.now) for _ in range(3)]
    for lead_id in ids:
        spool.put(lead_id, clock.now, Lead(phone="+79991234567", email="a@example.com"))
    sender = FakeSender()
    log = MetaLog(cfg.meta_log_path, cfg.log_level, clock)
    result = flush_spool(spool, cfg, FAKE_ENV, sender, clock.now, log, batch=None)
    assert (result.sent, result.remaining, result.error_class) == (3, 0, None)
    assert spool.count() == 0
    assert sorted(m["Subject"] for m in sender.messages) == sorted(
        f"Заявка #{i} с сайта" for i in ids)
    assert all(m["Reply-To"] == "a@example.com" for m in sender.messages)


def test_flush_stops_at_first_failure(app_dir: Path) -> None:
    clock = Clock()
    cfg = load_config(app_dir, FAKE_ENV)
    spool = Spool(cfg.spool_dir)
    for _ in range(3):
        spool.put(new_lead_id(clock.now), clock.now, Lead(phone="+79991234567"))
    sender = smtp_down()
    log = MetaLog(cfg.meta_log_path, cfg.log_level, clock)
    result = flush_spool(spool, cfg, FAKE_ENV, sender, clock.now, log, batch=None)
    assert sender.calls == 1
    assert result.error_class == "SMTPServerDisconnected"
    assert result.remaining == 3
    assert spool.count() == 3


def test_expired_after_retention(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    assert app.config is not None
    spool = Spool(app.config.spool_dir)
    old_id = new_lead_id(clock.now - timedelta(days=15))
    fresh_id = new_lead_id(clock.now - timedelta(days=13))
    spool.put(old_id, clock.now - timedelta(days=14, minutes=1), Lead(phone="+79990000001"))
    spool.put(fresh_id, clock.now - timedelta(days=13), Lead(phone="+79990000002"))
    post(app, valid_form(clock))
    assert spool_files(app_dir) == []
    subjects = [m["Subject"] for m in sender.messages]
    assert f"Заявка #{old_id} с сайта" not in subjects
    assert f"Заявка #{fresh_id} с сайта" in subjects
    expired = [line for line in meta_lines(app_dir) if line["event"] == "expired"]
    assert [line["lead_id"] for line in expired] == [old_id]


def test_retention_from_config(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir, sender=smtp_down(),
                                  env_overrides={"LEAD_SPOOL_RETENTION_DAYS": "1"})
    post(app, valid_form(clock))
    assert len(spool_files(app_dir)) == 1
    clock.advance(days=1, minutes=1)
    post(app, valid_form(clock))
    # The day-old entry expired; only the new one is spooled.
    assert len(spool_files(app_dir)) == 1
    assert "expired" in events(app_dir)


def test_spool_cap_unavailable(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir, sender=smtp_down())
    assert app.config is not None
    assert app.config.spool_max_files == 100
    spool = Spool(app.config.spool_dir)
    for _ in range(100):
        spool.put(new_lead_id(clock.now), clock.now, Lead(phone="+79991234567"))
    resp = post(app, valid_form(clock))
    assert resp.status == 503
    assert resp.json == {"ok": False, "error": "unavailable"}
    assert len(spool_files(app_dir)) == 100
    last = meta_lines(app_dir)[-1]
    assert (last["event"], last["reason"]) == ("unavailable", "spool_full")


def test_spool_below_cap_accepts(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir, sender=smtp_down())
    assert app.config is not None
    spool = Spool(app.config.spool_dir)
    for _ in range(99):
        spool.put(new_lead_id(clock.now), clock.now, Lead(phone="+79991234567"))
    assert post(app, valid_form(clock)).status == 200
    assert len(spool_files(app_dir)) == 100


def test_state_dir_unwritable_unavailable(tmp_path: Path) -> None:
    app_dir = make_app_dir(tmp_path)
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("x")
    app, sender, clock = make_app(app_dir, env_overrides={"LEAD_STATE_DIR": str(blocker / "s")})
    resp = post(app, valid_form(clock))
    assert resp.status == 503
    assert resp.json["error"] == "unavailable"
    assert sender.calls == 0
    assert non_spool_state_files(app_dir) == []
