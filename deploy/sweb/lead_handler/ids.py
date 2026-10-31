"""ID заявки `YYMMDD-XXXXX`: дата UTC + 5 символов Crockford base32 из `secrets` (без ПД и IP)."""

from __future__ import annotations

import re
import secrets
from datetime import UTC, datetime

CROCKFORD_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
SUFFIX_LENGTH = 5
LEAD_ID_PATTERN = re.compile(r"^\d{6}-[0-9A-HJKMNP-TV-Z]{5}$")


def new_lead_id(now: datetime) -> str:
    """Новый ID заявки для момента `now`."""
    day = now.astimezone(UTC).strftime("%y%m%d")
    suffix = "".join(secrets.choice(CROCKFORD_ALPHABET) for _ in range(SUFFIX_LENGTH))
    return f"{day}-{suffix}"


def is_lead_id(value: str) -> bool:
    """Проверка формата ID (например, для имён файлов спула)."""
    return bool(LEAD_ID_PATTERN.match(value))
