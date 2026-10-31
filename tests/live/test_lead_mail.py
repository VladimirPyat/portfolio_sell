"""Live mail smoke (owner only): one «Проверка доставки» via the real SMTP.

Run: `uv run --locked pytest tests/live/test_lead_mail.py -m live_mail`
Uses `deploy/sweb/.env` (or `LEAD_ENV_FILE`) through the handler's own loader; values are never
printed. Never part of `check.sh` / `test_live.sh`.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime

import pytest

from lead_handler import DEFAULT_APP_DIR
from lead_handler.config import load_config, missing_required_keys
from lead_handler.envfile import load_environment
from lead_handler.ids import new_lead_id
from lead_handler.mailer import build_test_message, smtp_sender

pytestmark = pytest.mark.live_mail


def test_real_delivery_check_mail() -> None:
    # Env is read inside the test so deselected runs never touch the owner's env file.
    snapshot = load_environment(DEFAULT_APP_DIR, os.environ)
    missing = missing_required_keys(snapshot.values)
    if missing:
        pytest.skip(f"required keys missing: {', '.join(missing)}")
    cfg = load_config(DEFAULT_APP_DIR, snapshot.values)
    now = datetime.now(UTC)
    lead_id = new_lead_id(now)
    message = build_test_message(lead_id, now, snapshot.values)
    smtp_sender(cfg, snapshot.values).send(message)
    assert message["Subject"] == f"Проверка доставки #{lead_id}"
