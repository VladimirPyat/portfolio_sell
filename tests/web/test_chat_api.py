"""POST /chat and POST /chat/miss/{miss_id}/form_sent via TestClient (http_api.md S1)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.chat_support import (
    UNAVAILABLE,
    Clock,
    FakeLLM,
    all_miss_records,
    answer,
    classify,
    make_app,
    make_settings,
)

IPV4 = ("203.0.113.7", 50000)
IPV6 = ("2001:db8::7", 50000)
SITE = "https://agents-lab.example"


@dataclass
class Api:
    client: TestClient
    cls: FakeLLM
    ans: FakeLLM
    clock: Clock
    app: Any
    traces: Path

    def chat(self, message: Any, session_id: str | None = None, **kw: Any) -> Any:
        body: dict[str, Any] = {"message": message}
        if session_id is not None:
            body["session_id"] = session_id
        return self.client.post("/chat", json=body, **kw)


def _api(tmp_path: Path, *, peer: tuple[str, int] = IPV4, app_env: str = "dev",
         **settings_kw: Any) -> Api:
    settings = make_settings(tmp_path, app_env=app_env, **settings_kw)
    cls, ans, clock = FakeLLM(), FakeLLM(), Clock()
    app = make_app(settings, cls, ans, clock)
    return Api(TestClient(app, client=peer), cls, ans, clock, app, settings.traces_dir)


@pytest.fixture()
def api(tmp_path: Path) -> Api:
    return _api(tmp_path, chat_limit=5)


# ---- 200 shapes per route ---------------------------------------------------------------------


def test_off_topic_shape(api: Api) -> None:
    api.cls.push(classify("off_topic", None, reason="unrelated"))
    resp = api.chat("Напиши стишок")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"reply", "intent", "action", "chat_left", "session_id"}
    assert body["intent"] == "off_topic" and body["action"] is None
    assert body["chat_left"] == 4


def test_own_project_shape(api: Api) -> None:
    api.cls.push(classify("own_project", None))
    body = api.chat("Хочу бота для своего магазина").json()
    assert set(body) == {"reply", "intent", "action", "chat_left", "session_id"}
    assert body["action"] == "estimator"


def test_site_kb_shape(api: Api) -> None:
    api.cls.push(classify(tags=["budget"]))
    api.ans.push(answer("От 30 тысяч.", ["fx-pricing-cost"]))
    body = api.chat("Сколько стоит?").json()
    assert set(body) == {"reply", "intent", "kind", "action", "chat_left", "session_id"}
    assert body["kind"] == "faq" and body["action"] is None
    assert "used_ids" not in body and "tags" not in body


def test_feedback_form_shape(api: Api) -> None:
    api.cls.push(classify(tags=[]))
    body = api.chat("квантовая хромодинамика").json()
    assert set(body) == {"reply", "intent", "kind", "action", "miss_id", "chat_left",
                         "session_id"}
    assert body["action"] == "feedback_form" and body["miss_id"].startswith("m_")


# ---- sessions ---------------------------------------------------------------------------------


def test_session_reuse_unknown_malformed_and_expiry(api: Api) -> None:
    api.cls.default = classify("off_topic", None, reason="unrelated")
    sid = api.chat("a").json()["session_id"]
    assert api.chat("b", sid).json()["session_id"] == sid
    assert api.chat("c", "unknown_session_123").json()["session_id"] != "unknown_session_123"
    resp = api.chat("d", "../../etc/passwd")
    assert resp.status_code == 200 and resp.json()["session_id"] != "../../etc/passwd"
    api.clock.advance(minutes=121)
    assert api.chat("e", sid).json()["session_id"] != sid


# ---- size errors, limit, invalid --------------------------------------------------------------


def test_empty_and_too_long_not_counted(api: Api) -> None:
    resp = api.chat("   \n ")
    assert resp.status_code == 400 and resp.json() == {"error": "empty"}
    resp = api.chat("я" * 1001)
    assert resp.status_code == 413 and resp.json() == {"error": "too_long"}
    assert api.cls.calls == []
    api.cls.push(classify("off_topic", None, reason="unrelated"))
    assert api.chat("я" * 1000).json()["chat_left"] == 4


def test_limit_chat_429_after_n(tmp_path: Path) -> None:
    api = _api(tmp_path, chat_limit=3)
    api.cls.default = classify("off_topic", None, reason="unrelated")
    lefts = [api.chat(f"m{i}").json()["chat_left"] for i in range(3)]
    assert lefts == [2, 1, 0]
    resp = api.chat("m3")
    assert resp.status_code == 429
    assert resp.json() == {"error": "limit_chat", "chat_left": 0}
    assert len(api.cls.calls) == 3  # denied message never reaches the LLM


def test_ipv6_client_counted_separately(tmp_path: Path) -> None:
    api4 = _api(tmp_path, chat_limit=1)
    api4.cls.default = classify("off_topic", None, reason="unrelated")
    assert api4.chat("x").status_code == 200
    assert api4.chat("x").status_code == 429
    v6 = TestClient(api4.app, client=IPV6)
    resp = v6.post("/chat", json={"message": "x"})
    assert resp.status_code == 200 and resp.json()["chat_left"] == 0


@pytest.mark.parametrize("raw", ["not json", '{"message": 5}', "{}", '{"session_id": "a"}',
                                 '["message"]'])
def test_invalid_body_400(api: Api, raw: str) -> None:
    resp = api.client.post("/chat", content=raw, headers={"Content-Type": "application/json"})
    assert resp.status_code == 400
    assert resp.json() == {"error": "invalid"}


def test_invalid_not_counted(api: Api) -> None:
    api.client.post("/chat", content="nope", headers={"Content-Type": "application/json"})
    api.cls.push(classify("off_topic", None, reason="unrelated"))
    assert api.chat("ok").json()["chat_left"] == 4


# ---- provider / internal errors ---------------------------------------------------------------


def test_provider_unavailable_503_counted(api: Api) -> None:
    api.cls.push(UNAVAILABLE)
    resp = api.chat("Сколько стоит?")
    assert resp.status_code == 503
    body = resp.json()
    assert body["error"] == "provider_unavailable" and body["chat_left"] == 4
    assert set(body) == {"error", "chat_left", "session_id"}
    assert "fake provider down" not in resp.text


def test_answer_invalid_after_repair_500(api: Api) -> None:
    api.cls.push(classify(tags=["budget"]))
    api.ans.push("garbage", "still garbage")
    resp = api.chat("Сколько стоит?")
    assert resp.status_code == 500
    assert resp.json() == {"error": "internal"}


def test_internal_500_without_details(api: Api) -> None:
    api.cls.push(RuntimeError("boom INTERNAL_SECRET_TEXT"))
    resp = api.chat("Сколько стоит?")
    assert resp.status_code == 500
    assert resp.json() == {"error": "internal"}
    assert "INTERNAL_SECRET_TEXT" not in resp.text and "Traceback" not in resp.text


def test_error_bodies_do_not_echo_input(api: Api) -> None:
    marker = "ECHO_MARKER_42"
    for resp in (api.chat(" " * 3), api.chat(marker * 100),
                 api.client.post("/chat", content=f'{{"message": {marker}}}',
                                 headers={"Content-Type": "application/json"})):
        assert marker not in resp.text


# ---- form_sent --------------------------------------------------------------------------------


def _miss(api: Api) -> tuple[str, str]:
    api.cls.push(classify(tags=[]))
    body = api.chat("квантовая хромодинамика").json()
    return body["miss_id"], body["session_id"]


def test_form_sent_200_idempotent_and_404(api: Api) -> None:
    miss_id, sid = _miss(api)
    url = f"/chat/miss/{miss_id}/form_sent"
    assert api.client.post(url, json={"session_id": sid}).json() == {"ok": True}
    again = api.client.post(url, json={"session_id": sid})
    assert again.status_code == 200 and again.json() == {"ok": True}
    assert [r["type"] for r in all_miss_records(api.traces)] == ["miss", "form_sent"]
    other = api.client.post(url, json={"session_id": "someone_else_session"})
    assert other.status_code == 404 and other.json() == {"error": "not_found"}
    unknown = api.client.post("/chat/miss/m_AAAAAAAAAAAA/form_sent", json={"session_id": sid})
    assert unknown.status_code == 404
    malformed = api.client.post("/chat/miss/xx/form_sent", json={"session_id": sid})
    assert malformed.status_code == 404
    assert [r["type"] for r in all_miss_records(api.traces)] == ["miss", "form_sent"]


def test_form_sent_expired_404(api: Api) -> None:
    miss_id, sid = _miss(api)
    api.clock.advance(minutes=1441)
    resp = api.client.post(f"/chat/miss/{miss_id}/form_sent", json={"session_id": sid})
    assert resp.status_code == 404


def test_form_sent_not_counted(api: Api) -> None:
    miss_id, sid = _miss(api)  # chat_left 4
    for _ in range(3):
        api.client.post(f"/chat/miss/{miss_id}/form_sent", json={"session_id": sid})
    api.cls.push(classify("off_topic", None, reason="unrelated"))
    assert api.chat("x").json()["chat_left"] == 3


def test_form_sent_bad_body(api: Api) -> None:
    miss_id, _ = _miss(api)
    resp = api.client.post(f"/chat/miss/{miss_id}/form_sent", json={"name": "Иван"})
    assert resp.status_code in {400, 404}


# ---- CORS -------------------------------------------------------------------------------------


def _preflight(client: TestClient, origin: str, path: str = "/chat") -> Any:
    return client.options(path, headers={"Origin": origin,
                                         "Access-Control-Request-Method": "POST",
                                         "Access-Control-Request-Headers": "content-type"})


def test_cors_preflight_dev(api: Api) -> None:
    resp = _preflight(api.client, "http://127.0.0.1:5500")
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "*"
    assert "POST" in resp.headers["access-control-allow-methods"]
    assert "access-control-allow-credentials" not in resp.headers
    assert _preflight(api.client, "http://x", "/chat/miss/m_AAAAAAAAAAAA/form_sent"
                      ).status_code == 200


def test_cors_preflight_prod(tmp_path: Path) -> None:
    api = _api(tmp_path, app_env="prod", site_origin=SITE)
    ok = _preflight(api.client, SITE)
    assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == SITE
    bad = _preflight(api.client, "https://evil.example")
    assert bad.status_code == 400 and "access-control-allow-origin" not in bad.headers


# ---- server-side redaction --------------------------------------------------------------------


def test_server_redacts_phone_in_session_and_llm(api: Api) -> None:
    api.cls.push(classify(tags=["budget"]))
    api.ans.push(answer("От 30 тысяч.", ["fx-pricing-cost"]))
    body = api.chat("Сколько стоит? Мой номер +7 (916) 123-45-67").json()
    sessions = api.app.state.chat.assistant.sessions
    window = sessions.get_window(body["session_id"], 40, 100_000)
    assert "[PHONE_REDACTED]" in window[0].text and "916" not in window[0].text
    for fake in (api.cls, api.ans):
        sent = "\n".join(m["content"] for c in fake.calls for m in c["messages"])
        assert "[PHONE_REDACTED]" in sent and "123-45-67" not in sent


def test_server_redacts_phone_in_miss_log(api: Api) -> None:
    api.cls.push(classify(tags=[]))
    api.chat("квантовая хромодинамика 89161234567")
    [rec] = all_miss_records(api.traces)
    assert "[PHONE_REDACTED]" in rec["question"] and "89161234567" not in rec["question"]


def test_health_still_ok(api: Api) -> None:
    assert api.client.get("/health").json() == {"status": "ok"}
