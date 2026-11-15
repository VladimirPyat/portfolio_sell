"""WSGI-приложение `POST /lead` (контракт `lead_form.md`). Запускается через CGI или `serve`.

Порядок: ограниченный flush спула → лимит тела → Origin/HTTPS → разбор формы → honeypot / окно
времени (тихий `ok`) → согласие → поля → обязательные env-ключи → дневной лимит → ID → отправка,
при сбое SMTP — спул.
"""

from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

from lead_handler import DEFAULT_APP_DIR
from lead_handler.antispam import (
    ORIGIN_FORBIDDEN,
    ORIGIN_UNAVAILABLE,
    check_origin,
    fill_time_out_of_window,
    honeypot_filled,
)
from lead_handler.config import ConfigError, LeadConfig, load_config, missing_required_keys
from lead_handler.delivery import FlushResult, flush_spool
from lead_handler.envfile import EnvFileError, load_environment
from lead_handler.fsutil import ensure_private_dir
from lead_handler.ids import new_lead_id
from lead_handler.log import MetaLog
from lead_handler.mailer import SEND_ERRORS, Sender, build_lead_message, smtp_sender
from lead_handler.ratelimit import DailyLimiter
from lead_handler.spool import Spool
from lead_handler.texts import THANKS_PATH, error_page
from lead_handler.validate import consent_given, validate_lead

JSON_TYPE = "application/json"
FORM_TYPE = "application/x-www-form-urlencoded"
MAX_FORM_FIELDS = 32
MS_PER_SECOND = 1000

Clock = Callable[[], datetime]
SenderFactory = Callable[[LeadConfig, Mapping[str, str]], Sender]
StartResponse = Callable[..., Any]
Headers = list[tuple[str, str]]


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Outcome:
    """Результат обработки запроса (для ответа JSON / HTML)."""

    status: int
    ok: bool
    error: str | None = None
    lead_id: str | None = None
    fields: tuple[str, ...] = ()


def _accepted(lead_id: str) -> Outcome:
    return Outcome(HTTPStatus.OK, True, lead_id=lead_id)


def _rejected(status: int, error: str, fields: tuple[str, ...] = ()) -> Outcome:
    return Outcome(status, False, error=error, fields=fields)


UNAVAILABLE = _rejected(HTTPStatus.SERVICE_UNAVAILABLE, "unavailable")


class LeadApp:
    """WSGI callable. Зависимости (env, часы, отправитель) внедряются — удобно для тестов."""

    def __init__(
        self,
        app_dir: Path,
        env: Mapping[str, str],
        clock: Clock,
        sender_factory: SenderFactory,
    ) -> None:
        self.app_dir = app_dir
        self.env = dict(env)
        self.clock = clock
        self.sender_factory = sender_factory
        self.config: LeadConfig | None
        self.config_error: ConfigError | None
        try:
            self.config = load_config(app_dir, self.env)
            self.config_error = None
        except ConfigError as exc:
            self.config = None
            self.config_error = exc

    def __call__(self, environ: dict[str, Any], start_response: StartResponse) -> Iterable[bytes]:
        status, headers, body = self.handle(environ)
        start_response(f"{int(status)} {HTTPStatus(status).phrase}", headers)
        return [body]

    def handle(self, environ: Mapping[str, Any]) -> tuple[int, Headers, bytes]:
        """Обработать запрос и вернуть (status, headers, body)."""
        started = time.monotonic()
        method = str(environ.get("REQUEST_METHOD", "GET")).upper()
        if method != "POST":
            if self.config is not None:
                MetaLog(self.config.meta_log_path, self.config.log_level, self.clock).event(
                    "method_not_allowed"
                )
            body = {"ok": False, "error": "method_not_allowed"}
            return self._json(HTTPStatus.METHOD_NOT_ALLOWED, body, [("Allow", "POST")])
        if self.config is None:
            key = self.config_error.key if self.config_error else None
            print(f"lead_handler: config error (key={key})", file=sys.stderr)
            return self._render(environ, UNAVAILABLE)
        log = MetaLog(self.config.meta_log_path, self.config.log_level, self.clock)
        outcome = self._process(environ, self.config, log, started)
        return self._render(environ, outcome)

    # --- request flow -------------------------------------------------------------------

    def _process(
        self, environ: Mapping[str, Any], cfg: LeadConfig, log: MetaLog, started: float
    ) -> Outcome:
        def done(outcome: Outcome, event: str, **meta: Any) -> Outcome:
            duration_ms = round((time.monotonic() - started) * MS_PER_SECOND)
            log.event(event, lead_id=outcome.lead_id, duration_ms=duration_ms, **meta)
            return outcome

        now = self.clock()
        try:
            ensure_private_dir(cfg.state_dir)
        except OSError as exc:
            return done(UNAVAILABLE, "unavailable", reason="state_unwritable",
                        error=type(exc).__name__)

        missing = missing_required_keys(self.env)
        spool = Spool(cfg.spool_dir)
        flush = FlushResult()
        if not missing:
            try:
                flush = flush_spool(spool, cfg, self.env, self.sender_factory(cfg, self.env),
                                    now, log, cfg.flush_batch)
            except (OSError, ValueError) as exc:
                log.event("flush_error", level="WARNING", error=type(exc).__name__)

        form, body_error = self._read_form(environ, cfg)
        if body_error is not None:
            status = (HTTPStatus.REQUEST_ENTITY_TOO_LARGE if body_error == "body_too_large"
                      else HTTPStatus.BAD_REQUEST)
            return done(_rejected(status, "invalid"), "invalid", reason=body_error)

        verdict = check_origin(environ, cfg)
        if verdict == ORIGIN_UNAVAILABLE:
            return done(UNAVAILABLE, "unavailable", reason="site_origin_missing")
        if verdict == ORIGIN_FORBIDDEN:
            return done(_rejected(HTTPStatus.FORBIDDEN, "forbidden"), "forbidden")

        if honeypot_filled(form) or fill_time_out_of_window(form, now, cfg):
            # Bots get a success-looking answer; nothing is sent, stored or counted.
            log.event("spam", duration_ms=round((time.monotonic() - started) * MS_PER_SECOND))
            return _accepted(new_lead_id(now))

        if not consent_given(form):
            return done(_rejected(HTTPStatus.BAD_REQUEST, "consent_required"), "consent_required")
        result = validate_lead(form, cfg)
        if result.lead is None:
            fields = result.invalid_fields
            return done(_rejected(HTTPStatus.BAD_REQUEST, "invalid", fields), "invalid",
                        fields=list(fields))
        if missing:
            return done(UNAVAILABLE, "unavailable", reason="config_missing", keys=missing)

        try:
            limiter = DailyLimiter(cfg.ratelimit_dir, cfg.limit_per_day)
            allowed = limiter.hit(str(environ.get("REMOTE_ADDR") or ""), now)
        except (OSError, ValueError) as exc:
            return done(UNAVAILABLE, "unavailable", reason="state_error", error=type(exc).__name__)
        if not allowed:
            return done(_rejected(HTTPStatus.TOO_MANY_REQUESTS, "limit"), "limit")

        lead_id = new_lead_id(now)
        smtp_error = flush.error_class
        if smtp_error is None:
            message = build_lead_message(lead_id, result.lead, now, self.env)
            try:
                self.sender_factory(cfg, self.env).send(message)
                return done(_accepted(lead_id), "sent")
            except SEND_ERRORS as exc:
                smtp_error = type(exc).__name__

        try:
            if spool.count() >= cfg.spool_max_files:
                return done(UNAVAILABLE, "unavailable", reason="spool_full", smtp_error=smtp_error)
            spool.put(lead_id, now, result.lead)
        except (OSError, ValueError) as exc:
            return done(UNAVAILABLE, "unavailable", reason="state_error",
                        error=type(exc).__name__, smtp_error=smtp_error)
        return done(_accepted(lead_id), "spooled", smtp_error=smtp_error)

    @staticmethod
    def _read_form(
        environ: Mapping[str, Any], cfg: LeadConfig
    ) -> tuple[dict[str, str], str | None]:
        """Прочитать urlencoded-тело в пределах `max_body_bytes`; вернуть (форма, код ошибки)."""
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            return {}, "bad_length"
        if length > cfg.max_body_bytes:
            return {}, "body_too_large"
        content_type = str(environ.get("CONTENT_TYPE") or "").lower()
        if content_type and not content_type.startswith(FORM_TYPE):
            return {}, "content_type"
        raw = environ["wsgi.input"].read(length) if length > 0 else b""
        try:
            parsed = parse_qs(raw.decode("utf-8", errors="replace"), keep_blank_values=True,
                              max_num_fields=MAX_FORM_FIELDS)
        except ValueError:
            return {}, "too_many_fields"
        return {key: values[0] for key, values in parsed.items() if values}, None

    # --- responses ----------------------------------------------------------------------

    @staticmethod
    def _base_headers(content_type: str) -> Headers:
        return [
            ("Content-Type", content_type),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
        ]

    def _json(
        self, status: int, payload: Mapping[str, Any], extra: Headers | None = None
    ) -> tuple[int, Headers, bytes]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = self._base_headers(f"{JSON_TYPE}; charset=utf-8") + (extra or [])
        return status, headers, body

    def _render(self, environ: Mapping[str, Any], outcome: Outcome) -> tuple[int, Headers, bytes]:
        if JSON_TYPE in str(environ.get("HTTP_ACCEPT") or ""):
            payload: dict[str, Any] = {"ok": outcome.ok}
            if outcome.ok:
                payload["lead_id"] = outcome.lead_id
            else:
                payload["error"] = outcome.error
                if outcome.fields:
                    payload["fields"] = list(outcome.fields)
            return self._json(outcome.status, payload)
        if outcome.ok:
            headers = self._base_headers("text/plain; charset=utf-8") + [("Location", THANKS_PATH)]
            return HTTPStatus.SEE_OTHER, headers, b""
        page = error_page(outcome.error or "unavailable").encode("utf-8")
        return outcome.status, self._base_headers("text/html; charset=utf-8"), page


def create_app(
    app_dir: Path | None = None,
    env: Mapping[str, str] | None = None,
    clock: Clock | None = None,
    sender_factory: SenderFactory | None = None,
) -> LeadApp:
    """Собрать приложение. Без `env` — env-файл (`LEAD_ENV_FILE` / `<app dir>/.env`) + процесс."""
    base = app_dir or DEFAULT_APP_DIR
    env_file_error: EnvFileError | None = None
    if env is not None:
        values: dict[str, str] = dict(env)
    else:
        try:
            values = load_environment(base, os.environ).values
        except EnvFileError as exc:
            # Process env alone still builds an app that answers `unavailable` (no secret values).
            env_file_error = exc
            values = dict(os.environ)
    app = LeadApp(base, values, clock or utc_now, sender_factory or smtp_sender)
    if env_file_error is not None:
        app.config = None
        app.config_error = ConfigError(
            f"secret env file rejected reason={env_file_error.reason}",
            key="LEAD_ENV_FILE",
        )
    return app
