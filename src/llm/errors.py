"""Таксономия ошибок LLM: конфиг / транспорт / отказ провайдера / невалидный ответ."""

from __future__ import annotations


class LlmError(Exception):
    """Базовый класс ошибок слоя LLM; `code` — стабильный код для логов (без деталей провайдера)."""

    code: str = "llm_error"


class LlmConfigError(LlmError):
    """Статическая ошибка конфигурации: YAML, промпт, неизвестный провайдер, нет ключа.

    В `APP_ENV=prod` должна проявляться на старте (`require_tasks_ready`), не на первом запросе.
    """

    code = "llm_config"


class LlmTransportError(LlmError):
    """Транзиентный сбой транспорта после исчерпания `retries` (5xx, 429, сеть, таймаут).

    API → HTTP 503 `provider_unavailable`.
    """

    code = "llm_transport"


class LlmProviderRejected(LlmError):
    """Постоянный отказ провайдера (auth / bad request и т.п., HTTP 4xx кроме 429).

    Не ретраится. API → HTTP 500 `internal` (без деталей провайдера клиенту).
    """

    code = "llm_rejected"


class LlmResponseInvalid(LlmError):
    """Модель вернула текст, который не проходит строгий разбор/схему после repair.

    API → HTTP 500 `internal`.
    """

    code = "llm_response_invalid"


# Backward-compatible alias: historical name used by tests and callers for transport outage.
LlmUnavailable = LlmTransportError
