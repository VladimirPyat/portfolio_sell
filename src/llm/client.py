"""Совместимые реэкспорты прежнего `llm.client` (предпочитайте порты/фабрику напрямую)."""

from llm.adapter import LlmClient
from llm.errors import (
    LlmConfigError,
    LlmError,
    LlmProviderRejected,
    LlmResponseInvalid,
    LlmTransportError,
    LlmUnavailable,
)
from llm.factory import LazyTaskClient, check_task_ready, create_task_client, require_tasks_ready
from llm.ports import ChatModel, LlmResponse
from llm.prompts import fill_prompt

__all__ = [
    "ChatModel",
    "LazyTaskClient",
    "LlmClient",
    "LlmConfigError",
    "LlmError",
    "LlmProviderRejected",
    "LlmResponse",
    "LlmResponseInvalid",
    "LlmTransportError",
    "LlmUnavailable",
    "check_task_ready",
    "create_task_client",
    "fill_prompt",
    "require_tasks_ready",
]
