"""Дневной лимит заявок по хешу IP: соль и счётчики на сутки (UTC), прошлые дни удаляются.

Сырой IP никуда не пишется: ключ счётчика = sha256(соль дня + IP).
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import UTC, datetime
from pathlib import Path

from lead_handler.fsutil import ensure_private_dir, file_lock, write_private_file

SALT_PREFIX = "salt-"
COUNTS_PREFIX = "counts-"
COUNTS_SUFFIX = ".json"
LOCK_FILE = ".lock"
SALT_BYTES = 32
UNKNOWN_IP = "unknown"


def ip_hash(salt: str, ip: str) -> str:
    """Хеш IP с солью дня."""
    return hashlib.sha256(f"{salt}:{ip}".encode()).hexdigest()


class DailyLimiter:
    """Счётчик заявок на хеш IP в сутки; файлы — в `directory` (0700/0600)."""

    def __init__(self, directory: Path, limit: int) -> None:
        self.directory = directory
        self.limit = limit

    def _rotate(self, day: str) -> None:
        keep = {f"{SALT_PREFIX}{day}", f"{COUNTS_PREFIX}{day}{COUNTS_SUFFIX}"}
        for path in self.directory.iterdir():
            name = path.name
            if name.startswith((SALT_PREFIX, COUNTS_PREFIX)) and name not in keep:
                path.unlink(missing_ok=True)

    def _salt(self, day: str) -> str:
        path = self.directory / f"{SALT_PREFIX}{day}"
        if path.is_file():
            return path.read_text(encoding="ascii").strip()
        salt = secrets.token_hex(SALT_BYTES)
        write_private_file(path, salt.encode("ascii"))
        return salt

    def hit(self, ip: str, now: datetime) -> bool:
        """Учесть заявку; False — лимит на сегодня исчерпан (заявка не засчитывается)."""
        ensure_private_dir(self.directory)
        day = now.astimezone(UTC).strftime("%Y%m%d")
        with file_lock(self.directory / LOCK_FILE):
            self._rotate(day)
            key = ip_hash(self._salt(day), ip or UNKNOWN_IP)
            counts_path = self.directory / f"{COUNTS_PREFIX}{day}{COUNTS_SUFFIX}"
            counts: dict[str, int] = {}
            if counts_path.is_file():
                counts = json.loads(counts_path.read_text(encoding="utf-8"))
            used = int(counts.get(key, 0))
            if used >= self.limit:
                return False
            counts[key] = used + 1
            write_private_file(counts_path, json.dumps(counts).encode("utf-8"))
        return True
