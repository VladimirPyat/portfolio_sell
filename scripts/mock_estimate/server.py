#!/usr/bin/env python3
"""Canned POST /estimate (mode=mock) for S3a — stdlib only, no src/ imports.

Run from repo root:
  python scripts/mock_estimate/server.py

Env:
  MOCK_ESTIMATE_PORT  listen port (default 8081)
  MOCK_ESTIMATE_HOST  bind address (default 127.0.0.1; use 0.0.0.0 in Docker)
  MOCK_CORS_ORIGINS   comma-separated Origin allowlist (default: both prod
                      site URLs + common localhost origins)
"""

from __future__ import annotations

import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

DEFAULT_PORT = 8081
DEFAULT_HOST = "127.0.0.1"
MAX_TZ_CHARS = 4000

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
    # Metadata only: never body, never IP.
    print(f"mock_estimate method={method} path={path} status={status} duration_ms={duration_ms}",
          file=sys.stderr, flush=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "MockEstimate/1.0"

    def log_message(self, format: str, *args: object) -> None:
        # Suppress default access log (would include client address).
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
        self._send(200, CANNED, started=started, origin=origin)


def main() -> None:
    host = os.environ.get("MOCK_ESTIMATE_HOST", DEFAULT_HOST).strip() or DEFAULT_HOST
    port_raw = os.environ.get("MOCK_ESTIMATE_PORT", str(DEFAULT_PORT))
    try:
        port = int(port_raw)
    except ValueError:
        print(f"invalid MOCK_ESTIMATE_PORT={port_raw!r}", file=sys.stderr)
        sys.exit(2)
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"mock_estimate listening on http://{host}:{port}", file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("mock_estimate stopping", file=sys.stderr, flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
