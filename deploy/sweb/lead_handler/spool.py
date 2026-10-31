"""Спул заявок при сбое SMTP: `<state>/spool/<lead_id>.json` (файл 0600, каталог 0700)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from lead_handler.fsutil import ensure_private_dir, write_private_file
from lead_handler.ids import is_lead_id
from lead_handler.validate import Lead

SPOOL_SUFFIX = ".json"
FLUSH_LOCK_FILE = ".flush.lock"


@dataclass(frozen=True)
class SpoolEntry:
    """Заявка из спула."""

    path: Path
    lead_id: str
    received_at: datetime
    lead: Lead


class Spool:
    """Очередь неотправленных заявок."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    @property
    def lock_path(self) -> Path:
        return self.directory / FLUSH_LOCK_FILE

    def ensure(self) -> None:
        ensure_private_dir(self.directory)

    def paths(self) -> list[Path]:
        """Файлы спула, старые первыми (имя начинается с даты UTC)."""
        if not self.directory.is_dir():
            return []
        found = [
            path
            for path in self.directory.iterdir()
            if path.suffix == SPOOL_SUFFIX and is_lead_id(path.stem)
        ]
        return sorted(found, key=lambda p: (p.stat().st_mtime, p.name))

    def count(self) -> int:
        return len(self.paths())

    def put(self, lead_id: str, received_at: datetime, lead: Lead) -> Path:
        """Записать заявку новым файлом 0600."""
        self.ensure()
        path = self.directory / f"{lead_id}{SPOOL_SUFFIX}"
        payload = {
            "lead_id": lead_id,
            "received_at": received_at.isoformat(),
            "fields": lead.to_dict(),
        }
        write_private_file(path, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                           exclusive=True)
        return path

    def load(self, path: Path) -> SpoolEntry:
        data = json.loads(path.read_text(encoding="utf-8"))
        return SpoolEntry(
            path=path,
            lead_id=str(data["lead_id"]),
            received_at=datetime.fromisoformat(str(data["received_at"])),
            lead=Lead.from_dict(data["fields"]),
        )

    @staticmethod
    def remove(path: Path) -> None:
        path.unlink(missing_ok=True)
