"""KB-miss JSONL + registry: fields, no linkable ids, day files, modes, form_sent (D-004 v1.4)."""

from __future__ import annotations

import stat
from datetime import UTC, datetime
from pathlib import Path

from assistant.misses import MissRegistry
from tests.chat_support import (
    Clock,
    FakeLLM,
    all_miss_records,
    classify,
    make_app,
    make_settings,
    miss_files,
)

from .conftest import Rig, build_rig

MISS_KEYS = {"type", "ts", "miss_id", "question", "intent", "kind", "tags", "case", "miss_tag",
             "models", "prompts", "tokens"}
TOKEN_KEYS = {"classify_in", "classify_out", "answer_in", "answer_out"}


def _miss(rig: Rig, text: str = "квантовая хромодинамика",
          sid: str | None = None) -> tuple[str, str]:
    rig.cls.push(classify(tags=[]))
    res = rig.assistant.handle(sid, text)
    assert res.miss_id is not None
    return res.miss_id, res.session_id


def test_miss_record_fields_exact(rig: Rig) -> None:
    miss_id, sid = _miss(rig)
    [rec] = all_miss_records(rig.traces)
    assert set(rec) == MISS_KEYS
    assert rec["type"] == "miss" and rec["miss_id"] == miss_id
    assert rec["question"] == "квантовая хромодинамика"
    assert rec["intent"] == "site_kb" and rec["kind"] == "faq"
    assert rec["tags"] == [] and rec["case"] is None and rec["miss_tag"] is None
    assert set(rec["models"]) == {"classify", "answer"}
    assert set(rec["prompts"]) == {"classify", "answer"}
    assert set(rec["tokens"]) == TOKEN_KEYS
    assert rec["models"]["classify"] == "fake-cls" and rec["models"]["answer"] is None


def test_no_session_id_or_other_linking_value(rig: Rig) -> None:
    miss_id, sid = _miss(rig)
    _miss(rig, "абракадабра зюзюка", sid)
    raw = "".join(p.read_text(encoding="utf-8") for p in miss_files(rig.traces))
    assert sid not in raw
    assert "session" not in raw
    for rec in all_miss_records(rig.traces):
        assert set(rec) <= MISS_KEYS
    # The only identifier is miss_id; two misses of one session share no id value.
    ids = [r["miss_id"] for r in all_miss_records(rig.traces)]
    assert len(set(ids)) == 2


def test_file_per_local_day(tmp_path: Path) -> None:
    clock = Clock(datetime(2026, 11, 1, 21, 30, tzinfo=UTC))  # 00:30 MSK, 2 Nov
    rig = build_rig(tmp_path, clock=clock)
    _miss(rig)
    clock.advance(days=1)
    _miss(rig)
    names = [p.name for p in miss_files(rig.traces)]
    assert names == ["2026-11-02.jsonl", "2026-11-03.jsonl"]
    rec = all_miss_records(rig.traces)[0]
    assert rec["ts"].startswith("2026-11-02T00:30") and rec["ts"].endswith("+03:00")


def test_file_and_dir_modes(rig: Rig) -> None:
    _miss(rig)
    [path] = miss_files(rig.traces)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(rig.traces.stat().st_mode) == 0o700


def test_form_sent_marker_once(rig: Rig) -> None:
    miss_id, sid = _miss(rig)
    assert rig.assistant.mark_form_sent(miss_id, sid) is True
    assert rig.assistant.mark_form_sent(miss_id, sid) is True  # idempotent
    recs = all_miss_records(rig.traces)
    assert [r["type"] for r in recs] == ["miss", "form_sent"]
    assert set(recs[1]) == {"type", "ts", "miss_id"} and recs[1]["miss_id"] == miss_id


def test_form_sent_session_mismatch_rejected(rig: Rig) -> None:
    miss_id, _ = _miss(rig)
    other = rig.assistant.sessions.ensure(None)
    assert rig.assistant.mark_form_sent(miss_id, other) is False
    assert rig.assistant.mark_form_sent("m_unknownXXXXX", other) is False
    assert [r["type"] for r in all_miss_records(rig.traces)] == ["miss"]


def test_form_sent_expired_rejected(rig: Rig) -> None:
    miss_id, sid = _miss(rig)
    rig.clock.advance(minutes=1441)
    assert rig.assistant.mark_form_sent(miss_id, sid) is False
    assert [r["type"] for r in all_miss_records(rig.traces)] == ["miss"]


def test_registry_ttl_boundary() -> None:
    from datetime import timedelta

    clock = Clock()
    reg = MissRegistry(ttl=timedelta(minutes=10), clock=clock)
    reg.register("m_aaaaaaaaaaaa", "s1")
    clock.advance(minutes=10)
    assert reg.mark("m_aaaaaaaaaaaa", "s1") == "new"
    assert reg.mark("m_aaaaaaaaaaaa", "s1") == "duplicate"
    reg.register("m_bbbbbbbbbbbb", "s1")
    clock.advance(minutes=11)
    assert reg.mark("m_bbbbbbbbbbbb", "s1") == "not_found"


def test_disabled_flag_writes_nothing(tmp_path: Path) -> None:
    rig = build_rig(tmp_path, enabled=False)
    miss_id, sid = _miss(rig)
    assert rig.assistant.mark_form_sent(miss_id, sid) is True
    assert not rig.traces.exists()


def test_question_redacted_through_api(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    settings = make_settings(tmp_path)
    cls = FakeLLM().push(classify(tags=[]))
    client = TestClient(make_app(settings, cls, FakeLLM()), client=("203.0.113.7", 50000))
    resp = client.post("/chat", json={"message": "квантовая хромодинамика +7 916 123-45-67 a@b.ru"})
    assert resp.status_code == 200 and resp.json()["action"] == "feedback_form"
    [rec] = all_miss_records(settings.traces_dir)
    assert "[PHONE_REDACTED]" in rec["question"] and "[EMAIL_REDACTED]" in rec["question"]
    assert "916" not in rec["question"] and "a@b.ru" not in rec["question"]
    assert "203.0.113.7" not in "".join(p.read_text() for p in miss_files(settings.traces_dir))
