"""Дневные лимиты по солёному хешу IP — только в памяти, без логов (guard.md, D-025)."""

from __future__ import annotations

import hashlib
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class LimitResult:
    allowed: bool
    left: int | None  # None = unlimited


class DailyLimiter:
    """Счётчики операций на клиента за локальные сутки; соль и счётчики сменяются в полночь.

    Не пишет на диск и ничего не логирует (ни IP, ни хеш, ни соль). Один процесс (D-012).
    """

    def __init__(
        self,
        limits: dict[str, int],
        tz: ZoneInfo,
        clock: Callable[[], datetime],
    ) -> None:
        for op, value in limits.items():
            if value < 0:
                raise ValueError(f"limit for {op!r} must be >= 0")
        self._limits = dict(limits)
        self._tz = tz
        self._clock = clock
        self._lock = threading.Lock()
        self._day: date = self._today()
        self._salt = secrets.token_bytes(16)
        self._counters: dict[tuple[str, str], int] = {}

    def _today(self) -> date:
        return self._clock().astimezone(self._tz).date()

    def _rotate_if_needed(self) -> None:
        today = self._today()
        if today != self._day:
            self._day = today
            self._salt = secrets.token_bytes(16)
            self._counters.clear()

    def _key(self, ip: str) -> str:
        return hashlib.sha256(self._salt + ip.encode("utf-8")).hexdigest()

    def check_and_count(self, ip: str, op: str) -> LimitResult:
        """Учесть одну операцию `op`; при исчерпании лимита — отказ без учёта."""
        if op not in self._limits:
            raise KeyError(f"unknown limited operation {op!r}")
        limit = self._limits[op]
        if limit == 0:
            return LimitResult(allowed=True, left=None)
        with self._lock:
            self._rotate_if_needed()
            key = (op, self._key(ip))
            used = self._counters.get(key, 0)
            if used >= limit:
                return LimitResult(allowed=False, left=0)
            used += 1
            self._counters[key] = used
            return LimitResult(allowed=True, left=limit - used)
