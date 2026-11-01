"""assistant.sessions.SessionStore: ids, windows, history cap, TTL, LRU (assistant.md §Session)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from assistant import SessionStore
from tests.chat_support import Clock


def _store(clock: Clock, max_messages: int = 40, ttl_min: int = 120,
           max_sessions: int = 2000) -> SessionStore:
    return SessionStore(max_messages=max_messages, ttl=timedelta(minutes=ttl_min),
                        max_sessions=max_sessions, clock=clock)


def test_new_id_on_missing_and_unknown() -> None:
    store = _store(Clock())
    a = store.ensure(None)
    assert isinstance(a, str) and len(a) >= 20
    b = store.ensure("never-issued-by-server")
    assert b not in {a, "never-issued-by-server"}
    assert store.ensure(a) == a


def test_new_id_after_expiry_and_ttl_extends_on_access() -> None:
    clock = Clock()
    store = _store(clock, ttl_min=120)
    sid = store.ensure(None)
    clock.advance(minutes=119)
    assert store.ensure(sid) == sid  # refreshes last_seen
    clock.advance(minutes=119)
    assert store.ensure(sid) == sid
    clock.advance(minutes=121)
    fresh = store.ensure(sid)
    assert fresh != sid
    assert store.get_window(sid, 10, 1000) == []


def test_append_refreshes_ttl() -> None:
    clock = Clock()
    store = _store(clock, ttl_min=10)
    sid = store.ensure(None)
    clock.advance(minutes=9)
    store.append(sid, "user", "x")
    clock.advance(minutes=9)
    assert store.ensure(sid) == sid


def test_append_to_unknown_session_raises() -> None:
    with pytest.raises(KeyError):
        _store(Clock()).append("nope", "user", "x")


def test_window_by_messages() -> None:
    store = _store(Clock())
    sid = store.ensure(None)
    for i in range(6):
        store.append(sid, "user" if i % 2 == 0 else "assistant", f"m{i}")
    win = store.get_window(sid, 3, 10_000)
    assert [m.text for m in win] == ["m3", "m4", "m5"]
    assert [m.role for m in win] == ["assistant", "user", "assistant"]
    assert store.get_window(sid, 0, 10_000) == []


def test_window_by_chars_drops_oldest_first() -> None:
    store = _store(Clock())
    sid = store.ensure(None)
    for text in ("a" * 50, "b" * 30, "c" * 30):
        store.append(sid, "user", text)
    win = store.get_window(sid, 10, 60)
    assert [m.text[0] for m in win] == ["b", "c"]
    assert store.get_window(sid, 10, 29) == []


def test_history_max_messages_drops_oldest() -> None:
    store = _store(Clock(), max_messages=4)
    sid = store.ensure(None)
    for i in range(7):
        store.append(sid, "user", f"m{i}")
    assert [m.text for m in store.get_window(sid, 100, 10_000)] == ["m3", "m4", "m5", "m6"]


def test_max_sessions_lru_eviction() -> None:
    clock = Clock()
    store = _store(clock, max_sessions=2)
    a = store.ensure(None)
    clock.advance(seconds=1)
    b = store.ensure(None)
    clock.advance(seconds=1)
    assert store.ensure(a) == a  # a becomes most recent
    clock.advance(seconds=1)
    c = store.ensure(None)  # evicts b (least recently seen)
    assert len(store) == 2
    assert store.ensure(a) == a
    assert store.ensure(c) == c
    assert store.ensure(b) != b


def test_expired_sessions_swept_on_insert() -> None:
    clock = Clock()
    store = _store(clock, ttl_min=5)
    for _ in range(3):
        store.ensure(None)
    clock.advance(minutes=6)
    store.ensure(None)
    assert len(store) == 1
