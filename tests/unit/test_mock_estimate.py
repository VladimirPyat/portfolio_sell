"""Mock POST /estimate (scripts/mock_estimate/server.py) — S3a canned shape, no PD/IP logs."""

from __future__ import annotations

import importlib.util
import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from types import ModuleType

import pytest

from tests.chat_support import REPO

SCRIPT = REPO / "scripts" / "mock_estimate" / "server.py"


def _load_mock() -> ModuleType:
    spec = importlib.util.spec_from_file_location("mock_estimate_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def mock_mod() -> ModuleType:
    return _load_mock()


@pytest.fixture()
def mock_server(mock_mod: ModuleType, monkeypatch: pytest.MonkeyPatch):
    """Ephemeral ThreadingHTTPServer; capture metadata log lines (no body/IP)."""
    monkeypatch.setenv(
        "MOCK_CORS_ORIGINS",
        "https://www.agents-lab.ru,https://agents-lab.ru",
    )
    monkeypatch.setenv("MOCK_ESTIMATE_LIMIT_PER_DAY", "1")
    monkeypatch.delenv("MOCK_ESTIMATE_FORCE_ERROR", raising=False)
    lines: list[str] = []

    def _capture(method: str, path: str, status: int, started: float) -> None:
        # Mirror production _log format; collect instead of printing.
        import time

        duration_ms = int((time.perf_counter() - started) * 1000)
        lines.append(
            f"mock_estimate method={method} path={path} status={status} "
            f"duration_ms={duration_ms}"
        )

    monkeypatch.setattr(mock_mod, "_log", _capture)
    server = ThreadingHTTPServer(("127.0.0.1", 0), mock_mod.Handler)
    mock_mod.attach_runtime(server, limit=1)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        yield {"host": host, "port": port, "lines": lines, "mod": mock_mod}
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _post(
    server: dict,
    body: dict | None,
    *,
    origin: str | None = None,
) -> tuple[int, dict, str | None]:
    conn = HTTPConnection(server["host"], server["port"], timeout=5)
    raw = b"" if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if origin is not None:
        headers["Origin"] = origin
    n_before = len(server["lines"])
    conn.request("POST", "/estimate", body=raw, headers=headers)
    resp = conn.getresponse()
    payload = resp.read().decode("utf-8")
    status = resp.status
    allow = resp.getheader("Access-Control-Allow-Origin")
    conn.close()
    # Wait briefly for the handler thread to append the log line.
    for _ in range(50):
        if len(server["lines"]) > n_before:
            break
        threading.Event().wait(0.01)
    data = json.loads(payload) if payload else {}
    return status, data, allow


def test_mode_mock_returns_canned_shape(mock_server: dict) -> None:
    status, data, allow = _post(
        mock_server,
        {"mode": "mock"},
        origin="https://www.agents-lab.ru",
    )
    assert status == 200
    assert data == mock_server["mod"].CANNED
    assert data["mode"] == "mock"
    assert isinstance(data["message"], str) and data["message"]
    assert data["cta"] == {"path": "/lead.html", "label": "Оставить заявку"}
    assert allow == "https://www.agents-lab.ru"
    assert any(
        "method=POST" in line and "path=/estimate" in line and "status=200" in line
        for line in mock_server["lines"]
    )


def test_bad_mode_400(mock_server: dict) -> None:
    status, data, _ = _post(mock_server, {"mode": "live"})
    assert status == 400
    assert data == {"error": "unsupported_mode"}
    assert any("status=400" in line for line in mock_server["lines"])


def test_missing_mode_400(mock_server: dict) -> None:
    status, data, _ = _post(mock_server, {})
    assert status == 400
    assert data == {"error": "unsupported_mode"}


def test_logs_have_no_body_or_ip(mock_server: dict) -> None:
    marker = "SECRET_TZ_BODY_42"
    peer_like = "203.0.113.99"
    status, data, _ = _post(
        mock_server,
        {"mode": "mock", "tz_text": f"{marker} call me {peer_like}"},
        origin="https://agents-lab.ru",
    )
    assert status == 200
    assert data["mode"] == "mock"
    blob = "\n".join(mock_server["lines"])
    assert marker not in blob
    assert peer_like not in blob
    assert "tz_text" not in blob
    assert "SECRET" not in blob
    assert "method=POST" in blob and "path=/estimate" in blob


def test_cors_rejects_unknown_origin_on_options(mock_server: dict) -> None:
    conn = HTTPConnection(mock_server["host"], mock_server["port"], timeout=5)
    conn.request(
        "OPTIONS",
        "/estimate",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    resp = conn.getresponse()
    resp.read()
    status = resp.status
    allow = resp.getheader("Access-Control-Allow-Origin")
    conn.close()
    assert status == 400
    assert allow is None


def test_limit_one_per_day_second_request_is_limit(mock_server: dict) -> None:
    first_status, first_data, _ = _post(mock_server, {"mode": "mock", "tz_text": "первое ТЗ"})
    second_status, second_data, _ = _post(mock_server, {"mode": "mock", "tz_text": "второе ТЗ"})
    assert first_status == 200
    assert first_data["mode"] == "mock"
    assert second_status == 429
    assert second_data == {"error": "limit"}
    blob = "\n".join(mock_server["lines"])
    assert "первое ТЗ" not in blob
    assert "второе ТЗ" not in blob
    assert "127.0.0.1" not in blob


def test_raised_error_returns_error_code_and_message(
    mock_server: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom() -> str | None:
        raise RuntimeError("simulated estimator crash")

    monkeypatch.setattr(mock_server["mod"], "force_error_message", boom)
    status, data, _ = _post(mock_server, {"mode": "mock"})
    assert status == 500
    assert data["error"] == "error"
    assert data["message"] == "simulated estimator crash"
    blob = "\n".join(mock_server["lines"])
    assert "simulated estimator crash" not in blob
    assert "status=500" in blob


def test_health_ok(mock_server: dict) -> None:
    conn = HTTPConnection(mock_server["host"], mock_server["port"], timeout=5)
    conn.request("GET", "/health")
    resp = conn.getresponse()
    body = json.loads(resp.read().decode("utf-8"))
    assert resp.status == 200
    conn.close()
    assert body == {"status": "ok"}
