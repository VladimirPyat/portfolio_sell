"""guard.limits.DailyLimiter: counting, `left`, unlimited, rotation, no logging (guard.md S1)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from guard import DailyLimiter
from tests.chat_support import Clock

MSK = ZoneInfo("Europe/Moscow")
IP_A = "203.0.113.7"
IP_B = "2001:db8::42"


def _limiter(clock: Clock, chat: int = 20, estimate: int = 1) -> DailyLimiter:
    return DailyLimiter({"chat": chat, "estimate": estimate}, MSK, clock)


def test_counts_and_left_then_21st_denied() -> None:
    lim = _limiter(Clock())
    lefts = [lim.check_and_count(IP_A, "chat") for _ in range(20)]
    assert all(r.allowed for r in lefts)
    assert [r.left for r in lefts] == list(range(19, -1, -1))
    denied = lim.check_and_count(IP_A, "chat")
    assert denied.allowed is False and denied.left == 0
    # Denied attempts are not counted further, still denied.
    assert lim.check_and_count(IP_A, "chat").allowed is False


def test_zero_means_unlimited() -> None:
    lim = _limiter(Clock(), estimate=0)
    for _ in range(100):
        r = lim.check_and_count(IP_A, "estimate")
        assert r.allowed is True and r.left is None


def test_ops_counted_separately() -> None:
    lim = _limiter(Clock(), chat=2, estimate=1)
    assert lim.check_and_count(IP_A, "estimate").left == 0
    assert lim.check_and_count(IP_A, "estimate").allowed is False
    assert lim.check_and_count(IP_A, "chat").left == 1


def test_unknown_op_raises() -> None:
    with pytest.raises(KeyError):
        _limiter(Clock()).check_and_count(IP_A, "upload")


def test_negative_limit_rejected() -> None:
    with pytest.raises(ValueError):
        DailyLimiter({"chat": -1}, MSK, Clock())


def test_different_ips_independent() -> None:
    lim = _limiter(Clock(), chat=1)
    assert lim.check_and_count(IP_A, "chat").allowed
    assert not lim.check_and_count(IP_A, "chat").allowed
    assert lim.check_and_count(IP_B, "chat").allowed
    assert lim.check_and_count("unknown", "chat").allowed


def test_rotation_at_moscow_midnight_resets_counters_and_salt() -> None:
    # 2026-11-01 20:59 UTC = 23:59 MSK; +2 min → 00:01 MSK next day (UTC date unchanged).
    clock = Clock(datetime(2026, 11, 1, 20, 59, tzinfo=UTC))
    lim = _limiter(clock, chat=1)
    assert lim.check_and_count(IP_A, "chat").allowed
    assert not lim.check_and_count(IP_A, "chat").allowed
    salt_before = lim._salt
    clock.advance(minutes=2)
    assert clock().date() == datetime(2026, 11, 1, tzinfo=UTC).date()
    r = lim.check_and_count(IP_A, "chat")
    assert r.allowed and r.left == 0
    assert lim._salt != salt_before
    assert len(lim._counters) == 1


def test_no_rotation_within_same_local_day() -> None:
    clock = Clock(datetime(2026, 11, 1, 21, 1, tzinfo=UTC))  # 00:01 MSK 2 Nov
    lim = _limiter(clock, chat=1)
    lim.check_and_count(IP_A, "chat")
    clock.advance(hours=20)  # 20:01 MSK same day
    assert not lim.check_and_count(IP_A, "chat").allowed


def test_keys_are_salted_hashes_not_ips() -> None:
    lim = _limiter(Clock())
    lim.check_and_count(IP_A, "chat")
    keys = [k for _, k in lim._counters]
    assert IP_A not in repr(lim._counters)
    assert all(len(k) == 64 and all(c in "0123456789abcdef" for c in k) for k in keys)


def test_nothing_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    clock = Clock()
    lim = _limiter(clock, chat=1)
    lim.check_and_count(IP_A, "chat")
    lim.check_and_count(IP_A, "chat")
    clock.advance(days=1)
    lim.check_and_count(IP_B, "chat")
    assert caplog.records == []
