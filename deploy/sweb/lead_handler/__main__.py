"""CLI: `python -m lead_handler serve | flush | selftest [--send]` (из каталога приложения)."""

from __future__ import annotations

import argparse
import mimetypes
import os
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any
from urllib.parse import unquote
from wsgiref.simple_server import WSGIRequestHandler, make_server

from lead_handler import DEFAULT_APP_DIR
from lead_handler.app import LeadApp, StartResponse, create_app, utc_now
from lead_handler.config import (
    PROD_ENV,
    REQUIRED_ENV_KEYS,
    ConfigError,
    active_profile,
    load_config,
    missing_required_keys,
)
from lead_handler.delivery import flush_spool
from lead_handler.envfile import EnvFileError, EnvSnapshot, load_environment
from lead_handler.fsutil import ensure_private_dir
from lead_handler.ids import new_lead_id
from lead_handler.log import MetaLog
from lead_handler.mailer import SEND_ERRORS, build_test_message, smtp_sender
from lead_handler.spool import Spool

DEV_HOST = "127.0.0.1"
DEV_PORT = 5500
LEAD_PATHS = frozenset({"/lead", "/lead.cgi"})
INDEX_FILE = "index.html"
TEXT_PREFIXES = ("text/", "application/javascript", "application/json", "application/xml")

WsgiApp = Callable[[dict[str, Any], StartResponse], Iterable[bytes]]


class _QuietHandler(WSGIRequestHandler):
    """Лог запросов без адреса клиента."""

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write("serve: " + (format % args) + "\n")


def _static_app(root: Path) -> WsgiApp:
    root = root.resolve()

    def app(environ: dict[str, Any], start_response: StartResponse) -> Iterable[bytes]:
        method = str(environ.get("REQUEST_METHOD", "GET")).upper()
        if method not in {"GET", "HEAD"}:
            start_response("405 Method Not Allowed", [("Allow", "GET, HEAD")])
            return [b""]
        rel = unquote(str(environ.get("PATH_INFO") or "/")).lstrip("/")
        target = (root / rel).resolve()
        if target.is_dir():
            target = target / INDEX_FILE
        hidden = any(part.startswith(".") for part in Path(rel).parts)
        if hidden or not target.is_relative_to(root) or not target.is_file():
            start_response("404 Not Found", [("Content-Type", "text/plain; charset=utf-8")])
            return [b"not found"]
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if content_type.startswith(TEXT_PREFIXES):
            content_type += "; charset=utf-8"
        body = target.read_bytes()
        start_response("200 OK", [("Content-Type", content_type), ("Cache-Control", "no-store")])
        return [b"" if method == "HEAD" else body]

    return app


def _router(lead_app: LeadApp, static_root: Path) -> WsgiApp:
    static = _static_app(static_root)

    def app(environ: dict[str, Any], start_response: StartResponse) -> Iterable[bytes]:
        if environ.get("PATH_INFO") in LEAD_PATHS:
            return lead_app(environ, start_response)
        return static(environ, start_response)

    return app


def cmd_serve(app_dir: Path, snapshot: EnvSnapshot, landing: Path) -> int:
    """Локальный сервер: статика `ai_landing/` + `POST /lead` на одном origin (только dev)."""
    if active_profile(snapshot.values) == PROD_ENV:
        print("serve: refused — APP_ENV=prod (serve is for local dev only)", file=sys.stderr)
        return 2
    if not landing.is_dir():
        print(f"serve: landing dir not found: {landing}", file=sys.stderr)
        return 2
    lead_app = create_app(app_dir, snapshot.values)
    with make_server(DEV_HOST, DEV_PORT, _router(lead_app, landing),
                     handler_class=_QuietHandler) as server:
        print(f"serve: http://{DEV_HOST}:{DEV_PORT}/lead.html (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("serve: stopped")
    return 0


def cmd_flush(app_dir: Path, snapshot: EnvSnapshot) -> int:
    """Повторить отправку всего спула (для cron). Печатает только итог, без ПД."""
    env = snapshot.values
    cfg = load_config(app_dir, env)
    missing = missing_required_keys(env)
    if missing:
        print(f"flush: required keys missing: {', '.join(missing)}", file=sys.stderr)
        return 1
    log = MetaLog(cfg.meta_log_path, cfg.log_level, utc_now)
    result = flush_spool(Spool(cfg.spool_dir), cfg, env, smtp_sender(cfg, env), utc_now(), log,
                         batch=None)
    if result.sent or result.expired or result.remaining:
        print(f"flush: sent={result.sent} expired={result.expired} "
              f"remaining={result.remaining} smtp_error={result.error_class or '-'}")
    return 1 if result.smtp_failed else 0


def cmd_selftest(app_dir: Path, snapshot: EnvSnapshot, send: bool) -> int:
    """Проверка установки: env-файл, профиль, ключи (только имена), каталог состояния."""
    env = snapshot.values
    print(f"app dir: {app_dir}")
    print(f"env file: {snapshot.file_path} ({snapshot.file_status})")
    try:
        cfg = load_config(app_dir, env)
    except ConfigError as exc:
        print(f"config: ERROR {exc}")
        return 1
    print(f"profile: {cfg.profile}")
    print(f"smtp: {cfg.smtp_host}:{cfg.smtp_port}")
    if cfg.is_prod:
        print(f"site_origin: {cfg.site_origin or '(empty!)'}")
    missing = missing_required_keys(env)
    for key in REQUIRED_ENV_KEYS:
        print(f"{key}: {'missing' if key in missing else 'present'}")
    try:
        ensure_private_dir(cfg.state_dir)
        probe = cfg.state_dir / ".selftest"
        probe.write_bytes(b"")
        probe.unlink()
        print(f"state dir: {cfg.state_dir} (writable)")
    except OSError as exc:
        print(f"state dir: {cfg.state_dir} (NOT writable: {type(exc).__name__})")
        return 1
    print(f"spool files: {Spool(cfg.spool_dir).count()}")
    if missing:
        return 1
    if not send:
        print("selftest: OK (use --send to mail a test message)")
        return 0
    now = utc_now()
    lead_id = new_lead_id(now)
    try:
        smtp_sender(cfg, env).send(build_test_message(lead_id, now, env))
    except SEND_ERRORS as exc:
        print(f"send: FAILED ({type(exc).__name__})")
        return 1
    print(f"send: OK — «Проверка доставки #{lead_id}»")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lead_handler")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="local dev server: ai_landing + POST /lead")
    serve.add_argument("--landing", type=Path, default=DEFAULT_APP_DIR.parent.parent / "ai_landing")
    sub.add_parser("flush", help="retry spooled leads (cron)")
    selftest = sub.add_parser("selftest", help="check env/config/state; --send mails a test")
    selftest.add_argument("--send", action="store_true")
    args = parser.parse_args(argv)

    app_dir = DEFAULT_APP_DIR
    try:
        snapshot = load_environment(app_dir, os.environ)
    except EnvFileError as exc:
        print(f"env file error: path={exc.path} reason={exc.reason}", file=sys.stderr)
        return 2
    try:
        if args.command == "serve":
            return cmd_serve(app_dir, snapshot, args.landing)
        if args.command == "flush":
            return cmd_flush(app_dir, snapshot)
        return cmd_selftest(app_dir, snapshot, args.send)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
