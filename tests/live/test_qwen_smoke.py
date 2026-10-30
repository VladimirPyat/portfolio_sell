"""Live Qwen smoke — requires QWEN_API_KEY (env or readable .env) and network."""

from __future__ import annotations

import pytest

from core.settings import Settings
from llm.client import create_task_client

pytestmark = pytest.mark.live


def _has_qwen_key() -> bool:
    return bool(Settings().api_key_for_env("QWEN_API_KEY"))


@pytest.mark.skipif(not _has_qwen_key(), reason="QWEN_API_KEY not set")
def test_qwen_smoke_chat() -> None:
    client = create_task_client("smoke_chat")
    result = client.chat("Reply with the single word: pong")
    assert result.text
    assert len(result.text.strip()) > 0
    assert result.provider == "qwen"
    assert result.model == "qwen-flash"
