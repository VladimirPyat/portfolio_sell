"""Серверные сессии чата в памяти: TTL, лимит истории, LRU-вытеснение (один процесс, D-012)."""

from __future__ import annotations

import secrets
import threading
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal

Role = Literal["user", "assistant"]


@dataclass(frozen=True)
class Message:
    role: Role
    text: str


@dataclass
class _Session:
    created_at: datetime
    last_seen: datetime
    messages: deque[Message] = field(default_factory=deque)


class SessionStore:
    """Хранит только редактированный текст ходов; теряется при рестарте (принято)."""

    def __init__(
        self,
        *,
        max_messages: int,
        ttl: timedelta,
        max_sessions: int,
        clock: Callable[[], datetime],
    ) -> None:
        self._max_messages = max_messages
        self._ttl = ttl
        self._max_sessions = max_sessions
        self._clock = clock
        self._lock = threading.Lock()
        self._sessions: OrderedDict[str, _Session] = OrderedDict()

    def __len__(self) -> int:
        return len(self._sessions)

    def _expired(self, session: _Session, now: datetime) -> bool:
        return now - session.last_seen > self._ttl

    def _sweep(self, now: datetime) -> None:
        # Ordered by last_seen (LRU order), so stop at the first live session.
        while self._sessions:
            sid, oldest = next(iter(self._sessions.items()))
            if not self._expired(oldest, now):
                break
            del self._sessions[sid]

    def ensure(self, session_id: str | None) -> str:
        """Вернуть живой id (и продлить его) или выдать новый для missing / unknown / expired."""
        now = self._clock()
        with self._lock:
            if session_id is not None:
                session = self._sessions.get(session_id)
                if session is not None and not self._expired(session, now):
                    session.last_seen = now
                    self._sessions.move_to_end(session_id)
                    return session_id
                self._sessions.pop(session_id, None)
            self._sweep(now)
            new_id = secrets.token_urlsafe(16)
            self._sessions[new_id] = _Session(
                created_at=now,
                last_seen=now,
                messages=deque(maxlen=self._max_messages),
            )
            while len(self._sessions) > self._max_sessions:
                self._sessions.popitem(last=False)
            return new_id

    def append(self, session_id: str, role: Role, text: str) -> None:
        now = self._clock()
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                raise KeyError("unknown session")
            session.messages.append(Message(role=role, text=text))
            session.last_seen = now
            self._sessions.move_to_end(session_id)

    def get_window(self, session_id: str, max_messages: int, max_chars: int) -> list[Message]:
        """Последние `max_messages` сообщений, не длиннее `max_chars` в сумме (старые — первыми)."""
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                return []
            recent = list(session.messages)[-max_messages:] if max_messages > 0 else []
        window: list[Message] = []
        total = 0
        for message in reversed(recent):
            total += len(message.text)
            if total > max_chars:
                break
            window.append(message)
        window.reverse()
        return window
