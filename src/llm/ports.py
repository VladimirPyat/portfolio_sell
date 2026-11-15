"""Порт чат-модели: то, что видят application-модули (assistant и др.)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LlmResponse:
    """Ответ одного вызова модели (метаданные для логов, без тел сообщений)."""

    text: str
    model: str
    provider: str
    prompt_version: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    latency_ms: int


class ChatModel(Protocol):
    """Входящий порт: один вызов chat-completions с уже отредактированными сообщениями.

    Реализации: адаптер OpenAI-compatible (`llm.adapter.LlmClient`), ленивая обёртка
    (`llm.factory.LazyTaskClient`), тестовые фейки. Не раскрывает SDK и конфиг провайдера.
    """

    def chat_messages(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool | None = None,
        prompt_vars: Mapping[str, str] | None = None,
    ) -> LlmResponse:
        """Отправить сообщения; вернуть текст и метаданные токенов/латентности.

        Raises:
            LlmConfigError: задача/ключ/промпт не сконфигурированы.
            LlmTransportError: исчерпаны повторы на транзиентной ошибке.
            LlmProviderRejected: постоянный отказ провайдера (4xx кроме 429).
        """
        ...
