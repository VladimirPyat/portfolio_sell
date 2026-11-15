"""Совместимые реэкспорты загрузки конфигов (канон — `llm.config` / `llm.prompts`)."""

from llm.config import DEFAULT_TIMEOUT_S, ProviderConfig, TaskConfig, load_providers, load_task
from llm.prompts import prompt_path, read_prompt

__all__ = [
    "DEFAULT_TIMEOUT_S",
    "ProviderConfig",
    "TaskConfig",
    "load_providers",
    "load_task",
    "prompt_path",
    "read_prompt",
]
