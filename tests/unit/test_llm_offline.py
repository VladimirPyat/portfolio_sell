"""Offline LLM client tests with mocked HTTP transport."""

from __future__ import annotations

import json

import httpx
import pytest

from core.settings import Settings
from llm.client import create_task_client


def _completion_payload(content: str = "pong") -> dict:
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 0,
        "model": "qwen-flash",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 2,
            "total_tokens": 12,
        },
    }


def test_smoke_chat_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QWEN_API_KEY", "test-key-not-real")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "qwen-flash"
        return httpx.Response(200, json=_completion_payload("ok-smoke"))

    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport)
    settings = Settings()
    client = create_task_client("smoke_chat", settings=settings, http_client=http_client)
    result = client.chat("ping")
    assert result.text == "ok-smoke"
    assert result.model == "qwen-flash"
    assert result.provider == "qwen"
    assert result.total_tokens == 12
    http_client.close()


def test_missing_key_fail_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("QWEN_API_KEY", raising=False)
    base = Settings()
    settings = Settings.model_construct(
        qwen_api_key=None,
        config_dir=base.config_dir,
        repo_root=base.repo_root,
    )
    with pytest.raises(ValueError, match="QWEN_API_KEY"):
        create_task_client("smoke_chat", settings=settings)
