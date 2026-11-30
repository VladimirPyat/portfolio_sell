"""Mixed conversation: no IP, no raw PD, no user text in logs; text only in redacted miss JSONL."""

from __future__ import annotations

import difflib
import ipaddress
import json
import logging
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.chat_support import (
    UNAVAILABLE,
    Clock,
    FakeLLM,
    answer,
    classify,
    make_app,
    make_settings,
    pd_samples,
)

PEERS = [("203.0.113.7", 50000), ("2001:db8::7", 50001)]
CANDIDATE = re.compile(r"[0-9A-Fa-f:.]{3,}")
USER_MARKER = "ЗЕБРОЖИРАФ"


def _ip_strings(text: str) -> list[str]:
    found: list[str] = []
    for token in CANDIDATE.findall(text):
        token = token.strip(".:")
        if token.count(".") == 3 or token.count(":") >= 2:
            try:
                ipaddress.ip_address(token)
            except ValueError:
                continue
            found.append(token)
    return found


def _raw_pd_fragments() -> list[str]:
    frags: list[str] = []
    for vec in pd_samples():
        if vec["input"] == vec["expected"]:
            continue
        sm = difflib.SequenceMatcher(None, vec["expected"], vec["input"], autojunk=False)
        for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
            frag = vec["input"][j1:j2].strip(" ,")
            if tag in {"replace", "insert"} and len(frag) >= 5:
                frags.append(frag)
    assert frags, "pd_vectors.json yielded no PD fragments"
    return frags


def test_ip_detector_sanity() -> None:
    assert _ip_strings("x 203.0.113.7 y") == ["203.0.113.7"]
    assert _ip_strings("peer=2001:db8::7,") == ["2001:db8::7"]
    assert _ip_strings("2026-11-01T09:00:00+03:00 v0.2.0 1.5") == []


def test_mixed_conversation_leaves_no_pd_or_ip(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    settings = make_settings(tmp_path, chat_limit=40)
    cls, ans = FakeLLM(), FakeLLM()
    app = make_app(settings, cls, ans, Clock())
    clients = [TestClient(app, client=peer) for peer in PEERS]
    sid: dict[int, str] = {}

    def chat(i: int, text: str) -> dict:
        body = {"message": text}
        if i in sid:
            body["session_id"] = sid[i]
        resp = clients[i].post("/chat?trace=QUERY_MARKER", json=body)
        data = resp.json()
        if "session_id" in data:
            sid[i] = data["session_id"]
        return data

    vectors = pd_samples()
    for n, vec in enumerate(vectors):
        i = n % 2
        if n % 3 == 0:
            cls.push(classify("off_topic", None, reason="unrelated"))
        else:
            cls.push(classify(tags=["budget"]))
            ans.push(answer(f"Ответ {USER_MARKER}-free.", ["fx-pricing-cost"]))
        chat(i, f"{vec['input']} {USER_MARKER}")
    # a KB miss with PD
    cls.push(classify(tags=[]))
    miss = chat(0, f"абракадабра зюзюка {USER_MARKER} +79991234567 ivan@mail.ru @ivan_tg "
                   "998877665544")
    assert miss["action"] == "feedback_form"
    clients[0].post(f"/chat/miss/{miss['miss_id']}/form_sent", json={"session_id": sid[0]})
    clients[1].post(f"/chat/miss/{miss['miss_id']}/form_sent", json={"session_id": "x_y"})
    # provider error, internal error, size errors, invalid body
    cls.push(UNAVAILABLE)
    assert clients[1].post("/chat", json={"message": f"{USER_MARKER} +79991234567"}
                           ).status_code == 503
    cls.push(RuntimeError(f"boom {USER_MARKER} ivan@mail.ru"))
    assert clients[0].post("/chat", json={"message": f"{USER_MARKER} ivan@mail.ru"}
                           ).status_code == 500
    clients[0].post("/chat", json={"message": USER_MARKER * 200})
    clients[0].post("/chat", content=f'{{"message": {USER_MARKER}}}',
                    headers={"Content-Type": "application/json"})

    # The TestClient's own httpx logger is client-side (it logs the request URL); server only.
    lines = [r.getMessage() for r in caplog.records if not r.name.startswith("httpx")]
    log_blob = "\n".join(lines)
    traces = settings.traces_dir
    trace_files = [p for p in traces.rglob("*") if p.is_file()]
    assert trace_files and all(p.parent.name == "kb_miss" and p.suffix == ".jsonl"
                               for p in trace_files)
    trace_blob = "\n".join(p.read_text(encoding="utf-8") for p in trace_files)

    # 1) no IPv4/IPv6 strings anywhere
    assert _ip_strings(log_blob) == []
    assert _ip_strings(trace_blob) == []
    # 2) no raw PD fragment anywhere
    for frag in _raw_pd_fragments():
        assert frag not in log_blob, frag
        assert frag not in trace_blob, frag
    # 3) user text only in kb_miss, redacted
    assert USER_MARKER not in log_blob
    assert USER_MARKER in trace_blob
    assert "[EMAIL_REDACTED]" in trace_blob or "[PHONE_REDACTED]" in trace_blob
    # 4) access log lines: method / route template / status / duration only
    access = [json.loads(line.split(" ", 1)[1]) for line in lines if line.startswith("access ")]
    assert access
    for rec in access:
        assert set(rec) == {"method", "route", "status", "duration_ms"}
    routes = {rec["route"] for rec in access}
    assert "/chat/miss/{miss_id}/form_sent" in routes and "/chat" in routes
    assert "QUERY_MARKER" not in log_blob
    assert miss["miss_id"] not in "\n".join(line for line in lines if line.startswith("access "))
    # 5) no salt/hash-like 64-hex strings in logs
    assert not re.search(r"\b[0-9a-f]{64}\b", log_blob)
    # 6) failed turns emit structured chat_turn failure metadata (API-002)
    turns = []
    for line in lines:
        if line.startswith("chat_turn "):
            turns.append(json.loads(line.split(" ", 1)[1]))
    failures = [t for t in turns if t.get("outcome") == "failure"]
    assert failures, "expected at least one failed-turn chat_turn event"
    for rec in failures:
        assert "error_code" in rec and "failed_step" in rec and "duration_ms" in rec
        assert "session_id" not in rec
        assert USER_MARKER not in json.dumps(rec)
