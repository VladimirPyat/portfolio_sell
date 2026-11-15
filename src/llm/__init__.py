"""Слой LLM: порт чат-модели, конфиг задач, OpenAI-адаптер, фабрика и разбор JSON."""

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
from llm.structured import call_json_with_repair, parse_json_model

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
    "call_json_with_repair",
    "check_task_ready",
    "create_task_client",
    "parse_json_model",
    "require_tasks_ready",
]
