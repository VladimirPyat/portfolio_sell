#!/usr/bin/env python3
"""Canned POST /estimate (mode=mock) for S3a — stdlib only, no src/ imports.

Run from repo root:
  python scripts/mock_estimate/server.py

Env:
  MOCK_ESTIMATE_PORT  listen port (default 8081)
  MOCK_ESTIMATE_HOST  bind address (default 127.0.0.1; use 0.0.0.0 in Docker)
  MOCK_CORS_ORIGINS   comma-separated Origin allowlist (default: both prod
                      site URLs + common localhost origins)
  MOCK_ESTIMATE_LIMIT_PER_DAY  estimates per client hash / day (default 1;
                      0 = unlimited)
  MOCK_ESTIMATE_FORCE_ERROR    non-empty → every valid POST /estimate returns
                      500 {error:"error", message:<value or default>}
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import sys
import threading
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

DEFAULT_PORT = 8081
DEFAULT_HOST = "127.0.0.1"
DEFAULT_LIMIT_PER_DAY = 1
MAX_TZ_CHARS = 4000
DEFAULT_FORCE_ERROR_MESSAGE = "mock estimate forced failure"

DEFAULT_CORS = (
    "https://www.agents-lab.ru,"
    "https://agents-lab.ru,"
    "http://127.0.0.1:5500,"
    "http://localhost:5500,"
    "http://127.0.0.1:8080,"
    "http://localhost:8080"
)

CANNED: dict[str, Any] = {
    "mode": "mock",
    "message": (
        "Оценка ТЗ сейчас в демо-режиме: реальное коммерческое предложение "
        "появится позже. Опишите задачу в заявке — обсудим сроки и бюджет."
    ),
    "cta": {"path": "/lead.html", "label": "Оставить заявку"},
}


def _cors_origins() -> set[str] | None:
    """None → reflect any Origin (`*`); else exact allowlist."""
    raw = os.environ.get("MOCK_CORS_ORIGINS", DEFAULT_CORS).strip()
    if raw == "*":
        return None
    return {part.strip() for part in raw.split(",") if part.strip()}


def _log(method: str, path: str, status: int, started: float) -> None:
    duration_ms = int((time.perf_counter() - started) * 1000)
    # Metadata only: never body, never IP, never IP hash.
    print(f"mock_estimate method={method} path={path} status={status} duration_ms={duration_ms}",
          file=sys.stderr, flush=True)


def error_body(code: str, message: str | None = None) -> dict[str, Any]:
    """JSON error: `error` code plus optional operator/debug `message`."""
    body: dict[str, Any] = {"error": code}
    text = (message or "").strip()
    if text:
        body["message"] = text
    return body


def limit_per_day() -> int:
    raw = os.environ.get("MOCK_ESTIMATE_LIMIT_PER_DAY", str(DEFAULT_LIMIT_PER_DAY)).strip()
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_LIMIT_PER_DAY
    return value if value >= 0 else DEFAULT_LIMIT_PER_DAY


def force_error_message() -> str | None:
    raw = os.environ.get("MOCK_ESTIMATE_FORCE_ERROR", "").strip()
    if not raw or raw in {"0", "false", "no"}:
        return None
    if raw in {"1", "true", "yes"}:
        return DEFAULT_FORCE_ERROR_MESSAGE
    return raw


class DailyHashLimiter:
    """In-memory daily counter keyed by a salted hash of the client address.

    Salt and counters rotate on the local calendar day. Nothing is logged.
    `limit == 0` means unlimited.
    """

    def __init__(self, limit: int) -> None:
        self.limit = max(0, int(limit))
        self._lock = threading.Lock()
        self._day = date.today()
        self._salt = secrets.token_bytes(16)
        self._counts: dict[str, int] = {}

    def _rotate_if_needed(self) -> None:
        today = date.today()
        if today != self._day:
            self._day = today
            self._salt = secrets.token_bytes(16)
            self._counts.clear()

    def allow(self, client_id: str) -> bool:
        if self.limit == 0:
            return True
        ident = client_id or "unknown"
        key = hashlib.sha256(self._salt + ident.encode("utf-8")).hexdigest()
        with self._lock:
            self._rotate_if_needed()
            used = self._counts.get(key, 0)
            if used >= self.limit:
                return False
            self._counts[key] = used + 1
            return True


def attach_runtime(server: ThreadingHTTPServer, *, limit: int | None = None) -> None:
    """Bind a per-process limiter to the HTTP server (tests share this helper)."""
    server.estimate_limiter = DailyHashLimiter(  # type: ignore[attr-defined]
        limit_per_day() if limit is None else limit
    )


class Handler(BaseHTTPRequestHandler):
    server_version = "MockEstimate/1.0"

    def log_message(self, format: str, *args: object) -> None:
        # Suppress default access log (would include client address).
        return

    def handle_error(self, request: object, client_address: object) -> None:
        # Default handler prints the client address; keep logs metadata-only.
        return

    def _send(self, status: int, body: dict[str, Any], *, started: float,
              origin: str | None) -> None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self._cors_headers(origin)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)
        _log(self.command, urlparse(self.path).path, status, started)

    def _cors_headers(self, origin: str | None) -> None:
        allow = _cors_origins()
        if allow is None:
            self.send_header("Access-Control-Allow-Origin", "*")
        elif origin and origin in allow:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self) -> None:  # noqa: N802
        started = time.perf_counter()
        origin = self.headers.get("Origin")
        allow = _cors_origins()
        path = urlparse(self.path).path
        if allow is not None and origin and origin not in allow:
            self.send_response(400)
            self.end_headers()
            _log("OPTIONS", path, 400, started)
            return
        self.send_response(204)
        self._cors_headers(origin)
        self.end_headers()
        _log("OPTIONS", path, 204, started)

    def do_GET(self) -> None:  # noqa: N802
        started = time.perf_counter()
        origin = self.headers.get("Origin")
        path = urlparse(self.path).path
        if path == "/health":
            self._send(200, {"status": "ok"}, started=started, origin=origin)
            return
        self._send(404, {"error": "not_found"}, started=started, origin=origin)

    def do_POST(self) -> None:  # noqa: N802
        started = time.perf_counter()
        origin = self.headers.get("Origin")
        path = urlparse(self.path).path
        if path != "/estimate":
            self._send(404, {"error": "not_found"}, started=started, origin=origin)
            return
        length_raw = self.headers.get("Content-Length", "0")
        try:
            length = int(length_raw)
        except ValueError:
            self._send(400, {"error": "invalid"}, started=started, origin=origin)
            return
        if length < 0 or length > 1_000_000:
            self._send(400, {"error": "invalid"}, started=started, origin=origin)
            return
        raw = self.rfile.read(length) if length else b""
        try:
            data = json.loads(raw.decode("utf-8") if raw else "null")
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send(400, {"error": "invalid"}, started=started, origin=origin)
            return
        if not isinstance(data, dict):
            self._send(400, {"error": "invalid"}, started=started, origin=origin)
            return
        mode = data.get("mode")
        if mode != "mock":
            self._send(400, {"error": "unsupported_mode"}, started=started, origin=origin)
            return
        tz_text = data.get("tz_text")
        if tz_text is not None and not isinstance(tz_text, str):
            self._send(400, {"error": "invalid"}, started=started, origin=origin)
            return
        if isinstance(tz_text, str) and len(tz_text) > MAX_TZ_CHARS:
            self._send(413, {"error": "too_long"}, started=started, origin=origin)
            return
        # session_id ignored; reserved for future KP
        limiter = getattr(self.server, "estimate_limiter", None)
        client_id = self.client_address[0] if self.client_address else "unknown"
        if limiter is not None and not limiter.allow(client_id):
            self._send(429, error_body("limit"), started=started, origin=origin)
            return
        forced = force_error_message()
        if forced is not None:
            raise RuntimeError(forced)
        self._send(200, CANNED, started=started, origin=origin)

    def handle_one_request(self) -> None:  # noqa: N802
        try:
            super().handle_one_request()
        except Exception as exc:  # noqa: BLE001 — mock must answer 500, not drop the socket
            started = time.perf_counter()
            origin = self.headers.get("Origin") if getattr(self, "headers", None) else None
            text = str(exc).strip() or DEFAULT_FORCE_ERROR_MESSAGE
            try:
                self._send(500, error_body("error", text), started=started, origin=origin)
            except Exception:  # noqa: BLE001
                return


def main() -> None:
    host = os.environ.get("MOCK_ESTIMATE_HOST", DEFAULT_HOST).strip() or DEFAULT_HOST
    port_raw = os.environ.get("MOCK_ESTIMATE_PORT", str(DEFAULT_PORT))
    try:
        port = int(port_raw)
    except ValueError:
        print(f"invalid MOCK_ESTIMATE_PORT={port_raw!r}", file=sys.stderr)
        sys.exit(2)
    server = ThreadingHTTPServer((host, port), Handler)
    attach_runtime(server)
    print(f"mock_estimate listening on http://{host}:{port}", file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("mock_estimate stopping", file=sys.stderr, flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
