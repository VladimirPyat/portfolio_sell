"""SMTP sender (mocked smtplib), CLI `serve|flush|selftest`, dev static server."""

from __future__ import annotations

import io
import smtplib
from datetime import UTC, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from lead_handler import __main__ as cli
from lead_handler.config import load_config
from lead_handler.ids import new_lead_id
from lead_handler.mailer import SmtpSender, build_test_message, smtp_sender
from lead_handler.spool import Spool
from lead_handler.validate import Lead

from .helpers import FAKE_ENV, FAKE_PASSWORD, Clock, events, make_app_dir

ENV_KEYS = ("APP_ENV", "LEAD_SMTP_USER", "LEAD_SMTP_PASSWORD", "LEAD_MAIL_TO", "LEAD_ENV_FILE",
            "LEAD_SMTP_HOST", "LEAD_SMTP_PORT", "LEAD_SMTP_TIMEOUT_S")


# --- SMTP sender ------------------------------------------------------------------------


def _msg() -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = "t"
    msg.set_content("x")
    return msg


def test_smtp_ssl_on_465() -> None:
    with mock.patch("lead_handler.mailer.smtplib.SMTP_SSL") as ssl_cls, \
            mock.patch("lead_handler.mailer.smtplib.SMTP") as plain_cls:
        client = ssl_cls.return_value.__enter__.return_value
        msg = _msg()
        SmtpSender("smtp.example.test", 465, 10, "u@example.test", "pw").send(msg)
    args, kwargs = ssl_cls.call_args
    assert args == ("smtp.example.test", 465)
    assert kwargs["timeout"] == 10
    assert kwargs["context"] is not None
    client.login.assert_called_once_with("u@example.test", "pw")
    client.send_message.assert_called_once_with(msg)
    plain_cls.assert_not_called()


def test_starttls_on_587() -> None:
    with mock.patch("lead_handler.mailer.smtplib.SMTP_SSL") as ssl_cls, \
            mock.patch("lead_handler.mailer.smtplib.SMTP") as plain_cls:
        client = plain_cls.return_value.__enter__.return_value
        SmtpSender("smtp.example.test", 587, 7, "u@example.test", "pw").send(_msg())
    assert plain_cls.call_args.kwargs["timeout"] == 7
    client.starttls.assert_called_once()
    assert client.starttls.call_args.kwargs["context"] is not None
    calls = [c[0] for c in client.method_calls]
    assert calls.index("starttls") < calls.index("login") < calls.index("send_message")
    ssl_cls.assert_not_called()


def test_smtp_sender_from_config(tmp_path: Path) -> None:
    cfg = load_config(make_app_dir(tmp_path), FAKE_ENV)
    sender = smtp_sender(cfg, FAKE_ENV)
    assert isinstance(sender, SmtpSender)
    assert (sender.host, sender.port, sender.timeout_s) == ("smtp.yandex.ru", 465, 10)
    assert sender.user == FAKE_ENV["LEAD_SMTP_USER"]


def test_test_message_has_no_pd() -> None:
    clock = Clock()
    lead_id = new_lead_id(clock.now)
    msg = build_test_message(lead_id, clock.now, FAKE_ENV)
    assert msg["Subject"] == f"Проверка доставки #{lead_id}"
    assert FAKE_PASSWORD not in msg.as_string()


# --- CLI ------------------------------------------------------------------------------


@pytest.fixture()
def cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    app_dir = make_app_dir(tmp_path)
    monkeypatch.setattr(cli, "DEFAULT_APP_DIR", app_dir)
    conf = tmp_path / "lead_fake.conf"
    monkeypatch.setenv("LEAD_ENV_FILE", str(conf))
    return app_dir, conf


def _write(conf: Path, values: dict[str, str]) -> None:
    import os

    conf.write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")
    os.chmod(conf, 0o600)


def test_selftest_prints_key_names_only(cli_env: tuple[Path, Path],
                                        capsys: pytest.CaptureFixture[str]) -> None:
    app_dir, conf = cli_env
    _write(conf, FAKE_ENV)
    assert cli.main(["selftest"]) == 0
    out = capsys.readouterr().out
    assert "LEAD_SMTP_PASSWORD: present" in out
    assert "profile: dev" in out
    assert "(loaded)" in out
    assert FAKE_PASSWORD not in out
    assert FAKE_ENV["LEAD_MAIL_TO"] not in out


def test_selftest_missing_key(cli_env: tuple[Path, Path],
                              capsys: pytest.CaptureFixture[str]) -> None:
    _, conf = cli_env
    _write(conf, {k: v for k, v in FAKE_ENV.items() if k != "LEAD_SMTP_PASSWORD"})
    assert cli.main(["selftest"]) == 1
    assert "LEAD_SMTP_PASSWORD: missing" in capsys.readouterr().out


def test_serve_refuses_prod(cli_env: tuple[Path, Path],
                            capsys: pytest.CaptureFixture[str]) -> None:
    _, conf = cli_env
    _write(conf, {**FAKE_ENV, "APP_ENV": "prod"})
    with mock.patch.object(cli, "make_server") as make_server:
        assert cli.main(["serve"]) == 2
    make_server.assert_not_called()
    assert "refused" in capsys.readouterr().err


def test_flush_missing_keys(cli_env: tuple[Path, Path]) -> None:
    _, conf = cli_env
    _write(conf, {"APP_ENV": "dev"})
    assert cli.main(["flush"]) == 1


def test_flush_closed_port_keeps_spool(cli_env: tuple[Path, Path],
                                       capsys: pytest.CaptureFixture[str]) -> None:
    app_dir, conf = cli_env
    _write(conf, {**FAKE_ENV, "LEAD_SMTP_HOST": "127.0.0.1", "LEAD_SMTP_PORT": "9",
                  "LEAD_SMTP_TIMEOUT_S": "2"})
    cfg = load_config(app_dir, FAKE_ENV)
    clock = Clock(datetime.now(UTC))
    Spool(cfg.spool_dir).put(new_lead_id(clock.now), clock.now, Lead(phone="+79991234567"))
    assert cli.main(["flush"]) == 1
    assert Spool(cfg.spool_dir).count() == 1
    assert events(app_dir) == ["retry_failed"]
    out = capsys.readouterr().out
    assert "remaining=1" in out
    assert "+7999" not in out


def test_flush_empty_spool_no_connection(cli_env: tuple[Path, Path]) -> None:
    _, conf = cli_env
    _write(conf, FAKE_ENV)
    with mock.patch("lead_handler.mailer.smtplib.SMTP_SSL") as ssl_cls:
        assert cli.main(["flush"]) == 0
    ssl_cls.assert_not_called()


def test_flush_sends_with_mocked_smtp(cli_env: tuple[Path, Path]) -> None:
    app_dir, conf = cli_env
    _write(conf, FAKE_ENV)
    cfg = load_config(app_dir, FAKE_ENV)
    clock = Clock(datetime.now(UTC))
    for _ in range(7):
        Spool(cfg.spool_dir).put(new_lead_id(clock.now), clock.now, Lead(phone="+79991234567"))
    with mock.patch("lead_handler.mailer.smtplib.SMTP_SSL") as ssl_cls:
        assert cli.main(["flush"]) == 0
    client = ssl_cls.return_value.__enter__.return_value
    assert client.send_message.call_count == 7
    assert Spool(cfg.spool_dir).count() == 0


def test_flush_smtp_auth_error(cli_env: tuple[Path, Path]) -> None:
    app_dir, conf = cli_env
    _write(conf, FAKE_ENV)
    cfg = load_config(app_dir, FAKE_ENV)
    clock = Clock(datetime.now(UTC))
    Spool(cfg.spool_dir).put(new_lead_id(clock.now), clock.now, Lead(phone="+79991234567"))
    with mock.patch("lead_handler.mailer.smtplib.SMTP_SSL") as ssl_cls:
        ssl_cls.return_value.__enter__.return_value.login.side_effect = (
            smtplib.SMTPAuthenticationError(535, b"no"))
        assert cli.main(["flush"]) == 1
    assert Spool(cfg.spool_dir).count() == 1


# --- dev static server ----------------------------------------------------------------


def _get(app: Any, path: str, method: str = "GET") -> tuple[str, bytes]:
    seen: list[str] = []

    def start_response(status: str, headers: list[tuple[str, str]]) -> None:
        seen.append(status)

    body = b"".join(app({"REQUEST_METHOD": method, "PATH_INFO": path,
                         "wsgi.input": io.BytesIO(b"")}, start_response))
    return seen[0], body


def test_static_server_no_traversal(tmp_path: Path) -> None:
    root = tmp_path / "site"
    root.mkdir()
    (root / "index.html").write_text("<h1>home</h1>", encoding="utf-8")
    (root / ".htaccess").write_text("deny", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("SECRET", encoding="utf-8")
    app = cli._static_app(root)
    assert _get(app, "/")[0].startswith("200")
    assert _get(app, "/index.html")[1] == b"<h1>home</h1>"
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/.htaccess", "/nope.html",
                 "/..%2fsecret.txt"):
        status, body = _get(app, path)
        assert status.startswith("404"), path
        assert b"SECRET" not in body
    assert _get(app, "/", method="POST")[0].startswith("405")


def test_router_sends_lead_paths_to_handler(tmp_path: Path) -> None:
    root = tmp_path / "site"
    root.mkdir()
    calls: list[str] = []

    def lead_app(environ: dict[str, Any], start_response: Any) -> list[bytes]:
        calls.append(environ["PATH_INFO"])
        start_response("200 OK", [])
        return [b""]

    router = cli._router(lead_app, root)  # type: ignore[arg-type]
    for path in ("/lead", "/lead.cgi"):
        _get(router, path, method="POST")
    assert calls == ["/lead", "/lead.cgi"]
