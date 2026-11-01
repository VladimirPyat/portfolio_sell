"""KB-промахи: реестр `miss_id → session_id` в памяти и JSONL-журнал (D-004 v1.4).

JSONL — единственное место с текстом пользователя (редактированный вопрос). В записи нет
`session_id`, IP, хеша IP; привязка к сессии живёт только в памяти (`MissRegistry`).
"""

from __future__ import annotations

import json
import os
import secrets
import threading
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

MISS_SUBDIR = "kb_miss"
DIR_MODE = 0o700
FILE_MODE = 0o600

MarkResult = Literal["new", "duplicate", "not_found"]


def new_miss_id() -> str:
    """`m_` + 12 url-safe chars."""
    return "m_" + secrets.token_urlsafe(9)


class MissRegistry:
    """`miss_id → (session_id, created)` с TTL; помнит отмеченные id (идемпотентность)."""

    def __init__(self, *, ttl: timedelta, clock: Callable[[], datetime]) -> None:
        self._ttl = ttl
        self._clock = clock
        self._lock = threading.Lock()
        self._items: dict[str, tuple[str, datetime]] = {}
        self._marked: set[str] = set()

    def _sweep(self, now: datetime) -> None:
        stale = [mid for mid, (_, created) in self._items.items() if now - created > self._ttl]
        for mid in stale:
            del self._items[mid]
            self._marked.discard(mid)

    def register(self, miss_id: str, session_id: str) -> None:
        now = self._clock()
        with self._lock:
            self._sweep(now)
            self._items[miss_id] = (session_id, now)

    def mark(self, miss_id: str, session_id: str) -> MarkResult:
        """`new` / `duplicate` (уже отмечен) / `not_found` (нет, истёк или чужая сессия)."""
        now = self._clock()
        with self._lock:
            item = self._items.get(miss_id)
            if item is None:
                return "not_found"
            owner, created = item
            if now - created > self._ttl:
                del self._items[miss_id]
                self._marked.discard(miss_id)
                return "not_found"
            if not secrets.compare_digest(owner, session_id):
                return "not_found"
            if miss_id in self._marked:
                return "duplicate"
            self._marked.add(miss_id)
            return "new"


class MissLog:
    """`<traces_dir>/kb_miss/YYYY-MM-DD.jsonl` (локальные сутки), 0600 / каталоги 0700."""

    def __init__(
        self,
        *,
        traces_dir: Path,
        tz: ZoneInfo,
        enabled: bool,
        clock: Callable[[], datetime],
    ) -> None:
        self._dir = traces_dir / MISS_SUBDIR
        self._traces_dir = traces_dir
        self._tz = tz
        self._enabled = enabled
        self._clock = clock
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return self._enabled

    def _now(self) -> datetime:
        return self._clock().astimezone(self._tz)

    def _ensure_dirs(self) -> None:
        for path in (self._traces_dir, self._dir):
            if not path.is_dir():
                path.mkdir(mode=DIR_MODE, parents=True, exist_ok=True)

    def _append(self, record: dict[str, Any]) -> None:
        if not self._enabled:
            return
        now = self._now()
        ordered = {"type": record["type"], "ts": now.isoformat(timespec="seconds")}
        ordered.update({k: v for k, v in record.items() if k != "type"})
        line = json.dumps(ordered, ensure_ascii=False)
        with self._lock:
            self._ensure_dirs()
            path = self._dir / f"{now.date().isoformat()}.jsonl"
            fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, FILE_MODE)
            with os.fdopen(fd, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")

    def write_miss(
        self,
        *,
        miss_id: str,
        question: str,
        intent: str,
        kind: str | None,
        tags: list[str],
        case: str | None,
        miss_tag: str | None,
        models: dict[str, str | None],
        prompts: dict[str, str | None],
        tokens: dict[str, int],
    ) -> None:
        """Запись промаха — поля строго по assistant.md §KB-miss log (без session_id)."""
        self._append(
            {
                "type": "miss",
                "miss_id": miss_id,
                "question": question,
                "intent": intent,
                "kind": kind,
                "tags": list(tags),
                "case": case,
                "miss_tag": miss_tag,
                "models": dict(models),
                "prompts": dict(prompts),
                "tokens": dict(tokens),
            }
        )

    def write_form_sent(self, miss_id: str) -> None:
        self._append({"type": "form_sent", "miss_id": miss_id})
