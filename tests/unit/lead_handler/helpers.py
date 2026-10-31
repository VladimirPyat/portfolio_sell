"""Shared helpers for lead handler tests: fake env, clock, SMTP sender, WSGI requests."""

from __future__ import annotations

import io
import json
import re
import shutil
import smtplib
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from lead_handler.app import LeadApp
from lead_handler.config import LeadConfig

REPO = Path(__file__).resolve().parents[3]
REAL_CONFIG = REPO / "deploy" / "sweb" / "lead_config.json"
FIXTURES = REPO / "tests" / "fixtures"

DEV_ORIGIN = "http://127.0.0.1:5500"
PROD_ORIGIN = "https://agents-lab.ru.swtest.ru"
CLIENT_IP = "203.0.113.77"
START = datetime(2026, 10, 31, 12, 0, tzinfo=UTC)

LEAD_ID_RE = re.compile(r"^\d{6}-[0-9A-HJKMNP-TV-Z]{5}$")

FAKE_PASSWORD = "fake-app-password-XYZ123"
FAKE_ENV: dict[str, str] = {
    "APP_ENV": "dev",
    "LEAD_SMTP_USER": "sender@example.test",
    "LEAD_SMTP_PASSWORD": FAKE_PASSWORD,
    "LEAD_MAIL_TO": "owner@example.test",
}


def load_samples() -> dict[str, Any]:
    return json.loads((FIXTURES / "lead_samples.json").read_text(encoding="utf-8"))


def pd_samples() -> dict[str, str]:
    """Contact values cut from the shared PD vectors (guard fixtures)."""
    vectors = {v["id"]: v["input"] for v in json.loads(
        (FIXTURES / "pd_vectors.json").read_text(encoding="utf-8"))}
    phone = re.search(r"\+7 \(\d{3}\) [\d-]+", vectors["phone_ru_plus"])
    email = re.search(r"\S+@\S+\.\w+", vectors["email_simple"])
    telegram = re.search(r"(?<!\w)@\w+", vectors["telegram_at"])
    max_handle = re.search(r"(?<!\w)@\w+", vectors["mixed"])
    assert phone and email and telegram and max_handle
    return {
        "phone": phone.group(0),
        "email": email.group(0),
        "telegram": telegram.group(0),
        "max": max_handle.group(0),
        "name": "Иван",
        "message": vectors["clean_no_pd"],
    }


class Clock:
    """Mutable injectable clock."""

    def __init__(self, now: datetime = START) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now = self.now + timedelta(**delta)


@dataclass
class FakeSender:
    """Records messages; raises `fail` (if set) on every send."""

    fail: BaseException | None = None
    messages: list[EmailMessage] = field(default_factory=list)
    calls: int = 0

    def send(self, message: EmailMessage) -> None:
        self.calls += 1
        if self.fail is not None:
            raise self.fail
        self.messages.append(message)

    def factory(self, cfg: LeadConfig, env: Mapping[str, str]) -> FakeSender:
        return self


def smtp_down() -> FakeSender:
    return FakeSender(fail=smtplib.SMTPServerDisconnected("connection lost"))


def make_app_dir(base: Path) -> Path:
    """App dir in tmp with the real tracked `lead_config.json` (state dir resolves inside)."""
    app_dir = base / "app"
    app_dir.mkdir()
    shutil.copy(REAL_CONFIG, app_dir / "lead_config.json")
    return app_dir


def make_app(
    app_dir: Path,
    sender: FakeSender | None = None,
    clock: Clock | None = None,
    env_overrides: Mapping[str, str | None] | None = None,
) -> tuple[LeadApp, FakeSender, Clock]:
    env = dict(FAKE_ENV)
    for key, value in (env_overrides or {}).items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    sender = sender or FakeSender()
    clock = clock or Clock()
    return LeadApp(app_dir, env, clock, sender.factory), sender, clock


def valid_form(clock: Clock, **fields: str) -> dict[str, str]:
    form = {
        "phone": "8 (999) 123-45-67",
        "consent": "yes",
        "website": "",
        "form_ts": str(int((clock.now - timedelta(seconds=30)).timestamp() * 1000)),
    }
    form.update(fields)
    return form


def environ(
    form: Mapping[str, str] | None = None,
    *,
    method: str = "POST",
    origin: str | None = DEV_ORIGIN,
    referer: str | None = None,
    accept_json: bool = True,
    ip: str = CLIENT_IP,
    https: bool = False,
    content_type: str = "application/x-www-form-urlencoded",
    body: bytes | None = None,
    content_length: str | None = None,
) -> dict[str, Any]:
    raw = body if body is not None else urlencode(form or {}).encode("utf-8")
    env: dict[str, Any] = {
        "REQUEST_METHOD": method,
        "PATH_INFO": "/lead",
        "CONTENT_TYPE": content_type,
        "CONTENT_LENGTH": content_length if content_length is not None else str(len(raw)),
        "wsgi.input": io.BytesIO(raw),
        "wsgi.url_scheme": "https" if https else "http",
        "REMOTE_ADDR": ip,
    }
    if origin is not None:
        env["HTTP_ORIGIN"] = origin
    if referer is not None:
        env["HTTP_REFERER"] = referer
    if accept_json:
        env["HTTP_ACCEPT"] = "application/json"
    if https:
        env["HTTPS"] = "on"
    return env


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes

    @property
    def json(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(self.body.decode("utf-8"))
        return data

    @property
    def text(self) -> str:
        return self.body.decode("utf-8")


def call(app: LeadApp, env: dict[str, Any]) -> Response:
    status, headers, body = app.handle(env)
    return Response(int(status), dict(headers), body)


def post(app: LeadApp, form: Mapping[str, str], **kwargs: Any) -> Response:
    return call(app, environ(form, **kwargs))


def state_dir(app_dir: Path) -> Path:
    return app_dir / "state"


def meta_lines(app_dir: Path) -> list[dict[str, Any]]:
    path = state_dir(app_dir) / "meta.log"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def events(app_dir: Path) -> list[str]:
    return [line["event"] for line in meta_lines(app_dir)]


def spool_files(app_dir: Path) -> list[Path]:
    spool = state_dir(app_dir) / "spool"
    return sorted(spool.glob("*.json")) if spool.is_dir() else []


def non_spool_state_files(app_dir: Path) -> list[Path]:
    root = state_dir(app_dir)
    if not root.is_dir():
        return []
    spool = root / "spool"
    return [p for p in root.rglob("*") if p.is_file() and spool not in p.parents]
