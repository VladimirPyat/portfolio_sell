"""Load non-secret contacts for КП from content/site/contacts.md."""

from __future__ import annotations

import re
from pathlib import Path

from proposal.kp_schema import KpContacts

_EMAIL = re.compile(r"mailto:([^)\s]+)|([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})")
_TG = re.compile(r"(https?://t\.me/[A-Za-z0-9_]+)|(@[A-Za-z][A-Za-z0-9_]{4,31})")


def load_kp_contacts(repo_root: Path, *, year: int = 2026) -> KpContacts:
    path = repo_root / "content" / "site" / "contacts.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    email = "vpyatnitsky@yandex.ru"
    telegram = "https://t.me/v_pyatnitsky"
    telegram_label = "@v_pyatnitsky"
    m = _EMAIL.search(text)
    if m:
        email = m.group(1) or m.group(2) or email
    for m in _TG.finditer(text):
        raw = m.group(1) or m.group(2) or ""
        if raw.startswith("http"):
            telegram = raw
            telegram_label = "@" + raw.rstrip("/").split("/")[-1]
        elif raw.startswith("@"):
            telegram_label = raw
            telegram = f"https://t.me/{raw[1:]}"
    return KpContacts(
        brand="Agents Lab",
        year=year,
        email=email,
        telegram=telegram,
        telegram_label=telegram_label,
    )
