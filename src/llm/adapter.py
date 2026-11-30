"""Инфраструктурный адаптер: OpenAI-compatible SDK → порт `ChatModel`."""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from typing import Any, cast

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError
from openai.types.chat import ChatCompletionMessageParam

from core.logging_setup import get_logger
from llm.config import ProviderConfig, TaskConfig
from llm.errors import LlmProviderRejected, LlmTransportError
from llm.ports import LlmResponse
from llm.prompts import fill_prompt

log = get_logger(__name__)

_RETRYABLE = (APIConnectionError, APITimeoutError, RateLimitError, APIStatusError)


class LlmClient:
    """Тонкая обёртка chat-completions над OpenAI SDK (любой совместимый `base_url`).

    Ретраи только по `task.retries` (`max_retries=0` у SDK). Логи — размеры/токены/латентность,
    без тел сообщений и ключей.
    """

    def __init__(
        self,
        *,
        provider: ProviderConfig,
        task: TaskConfig,
        api_key: str,
        system_prompt: str,
        model: str | None = None,
        http_client: Any | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.provider = provider
        self.task = task
        self.system_prompt = system_prompt
        self.model = model if model is not None else provider.resolve_model(task.model)
        self._sleep = sleep
        client_kwargs: dict[str, Any] = {
            "api_key": api_key,
            "base_url": provider.base_url,
            "max_retries": 0,
            "timeout": task.timeout_s,
        }
        if http_client is not None:
            client_kwargs["http_client"] = http_client
        self._client = OpenAI(**client_kwargs)

    def chat(self, user_text: str) -> LlmResponse:
        """Один пользовательский ход (smoke / простые вызовы)."""
        return self.chat_messages([{"role": "user", "content": user_text}])

    def chat_messages(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool | None = None,
        prompt_vars: Mapping[str, str] | None = None,
    ) -> LlmResponse:
        """System-промпт (плейсхолдеры) + `messages`; JSON-режим из task YAML по умолчанию.

        Raises:
            LlmProviderRejected: постоянный 4xx (кроме 429).
            LlmTransportError: исчерпаны попытки на транзиентной ошибке.
        """
        use_json = self.task.response_format == "json_object" if json_mode is None else json_mode
        payload = cast(
            list[ChatCompletionMessageParam],
            [{"role": "system", "content": fill_prompt(self.system_prompt, prompt_vars)}]
            + [{"role": m["role"], "content": m["content"]} for m in messages],
        )
        input_chars = sum(len(m["content"]) for m in messages)
        extra: dict[str, Any] = {}
        if use_json:
            extra["response_format"] = {"type": "json_object"}
        attempts = max(1, self.task.retries)
        t0 = time.perf_counter()
        for attempt in range(1, attempts + 1):
            try:
                completion = self._client.chat.completions.create(
                    model=self.model,
                    messages=payload,
                    temperature=self.task.temperature,
                    max_tokens=self.task.max_tokens,
                    **extra,
                )
            except _RETRYABLE as exc:
                status = getattr(exc, "status_code", None)
                if isinstance(exc, APIStatusError) and status is not None and status < 500:
                    if status != 429:
                        log.warning(
                            "llm_fail_fast task=%s provider=%s model=%s status=%s code=%s",
                            self.task.task,
                            self.provider.name,
                            self.model,
                            status,
                            LlmProviderRejected.code,
                        )
                        raise LlmProviderRejected(
                            f"provider rejected the call (HTTP {status})"
                        ) from exc
                log.warning(
                    "llm_retry task=%s provider=%s model=%s attempt=%s/%s err_type=%s",
                    self.task.task,
                    self.provider.name,
                    self.model,
                    attempt,
                    attempts,
                    type(exc).__name__,
                )
                if attempt == attempts:
                    raise LlmTransportError(
                        f"provider unavailable after {attempts} attempts"
                    ) from exc
                self._sleep(min(2 ** (attempt - 1), 8))
                continue
            choice = completion.choices[0].message.content or ""
            usage = completion.usage
            latency_ms = int((time.perf_counter() - t0) * 1000)
            prompt_tokens = usage.prompt_tokens if usage else None
            completion_tokens = usage.completion_tokens if usage else None
            total_tokens = usage.total_tokens if usage else None
            log.info(
                "llm_ok task=%s provider=%s model=%s prompt=%s json=%s attempt=%s "
                "messages=%s input_chars=%s reply_chars=%s latency_ms=%s "
                "prompt_tokens=%s completion_tokens=%s total_tokens=%s",
                self.task.task,
                self.provider.name,
                self.model,
                self.task.prompt_version,
                use_json,
                attempt,
                len(messages),
                input_chars,
                len(choice),
                latency_ms,
                prompt_tokens,
                completion_tokens,
                total_tokens,
            )
            return LlmResponse(
                text=choice,
                model=self.model,
                provider=self.provider.name,
                prompt_version=self.task.prompt_version,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_ms=latency_ms,
            )
        raise LlmTransportError("provider unavailable")  # unreachable: loop returns or raises
