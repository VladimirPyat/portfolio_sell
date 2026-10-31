"""Мета-лог (JSON lines): время, событие, lead_id, длительность, класс ошибки SMTP.

Никогда не пишет значения полей формы, IP или пароль — только метаданные.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from lead_handler.fsutil import append_private_line, ensure_private_dir

LEVELS = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40}
DEFAULT_LEVEL = "INFO"

MetaValue = str | int | float | bool | list[str] | None


class MetaLog:
    """Пишет одну JSON-строку на событие в `<state>/meta.log` (0600)."""

    def __init__(self, path: Path, level: str, clock: Callable[[], datetime]) -> None:
        self.path = path
        self.threshold = LEVELS.get(level.upper(), LEVELS[DEFAULT_LEVEL])
        self.clock = clock

    def event(self, event: str, *, level: str = DEFAULT_LEVEL, **meta: MetaValue) -> None:
        """Записать событие; `None`-поля опускаются. Ошибка записи → короткая строка в stderr."""
        if LEVELS.get(level, LEVELS[DEFAULT_LEVEL]) < self.threshold:
            return
        record: dict[str, MetaValue] = {"ts": self.clock().isoformat(), "event": event}
        record.update({key: value for key, value in meta.items() if value is not None})
        line = json.dumps(record, ensure_ascii=False, sort_keys=True)
        try:
            ensure_private_dir(self.path.parent)
            append_private_line(self.path, line)
        except OSError as exc:
            print(f"lead_handler: meta log not writable ({type(exc).__name__})", file=sys.stderr)
