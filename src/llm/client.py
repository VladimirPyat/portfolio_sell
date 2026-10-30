"""OpenAI-compatible transport with retries; task factory by name."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError
from openai.types.chat import ChatCompletionMessageParam

from core.logging_setup import get_logger
from core.settings import Settings, get_settings
from llm.registry import (
    ProviderConfig,
    TaskConfig,
    load_providers,
    load_task,
    read_prompt,
)

log = get_logger(__name__)

_RETRYABLE = (APIConnectionError, APITimeoutError, RateLimitError, APIStatusError)


@dataclass(frozen=True)
class LlmResponse:
    text: str
    model: str
    provider: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    latency_ms: int


class LlmClient:
    """Thin chat wrapper around the OpenAI SDK (any compatible base_url)."""

    def __init__(
        self,
        *,
        provider: ProviderConfig,
        task: TaskConfig,
        api_key: str,
        system_prompt: str,
        http_client: Any | None = None,
    ) -> None:
        self.provider = provider
        self.task = task
        self.system_prompt = system_prompt
        client_kwargs: dict[str, Any] = {
            "api_key": api_key,
            "base_url": provider.base_url,
        }
        if http_client is not None:
            client_kwargs["http_client"] = http_client
        self._client = OpenAI(**client_kwargs)

    def chat(self, user_text: str) -> LlmResponse:
        """Send one user turn; log sizes/tokens only (never message bodies)."""
        messages: list[ChatCompletionMessageParam] = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_text},
        ]
        attempts = max(1, self.task.retries)
        last_exc: Exception | None = None
        t0 = time.perf_counter()
        for attempt in range(1, attempts + 1):
            try:
                completion = self._client.chat.completions.create(
                    model=self.task.model,
                    messages=messages,
                    temperature=self.task.temperature,
                    max_tokens=self.task.max_tokens,
                )
                choice = completion.choices[0].message.content or ""
                usage = completion.usage
                latency_ms = int((time.perf_counter() - t0) * 1000)
                prompt_tokens = usage.prompt_tokens if usage else None
                completion_tokens = usage.completion_tokens if usage else None
                total_tokens = usage.total_tokens if usage else None
                log.info(
                    "llm_ok task=%s provider=%s model=%s attempt=%s "
                    "user_chars=%s reply_chars=%s latency_ms=%s "
                    "prompt_tokens=%s completion_tokens=%s total_tokens=%s",
                    self.task.task,
                    self.provider.name,
                    self.task.model,
                    attempt,
                    len(user_text),
                    len(choice),
                    latency_ms,
                    prompt_tokens,
                    completion_tokens,
                    total_tokens,
                )
                return LlmResponse(
                    text=choice,
                    model=self.task.model,
                    provider=self.provider.name,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    latency_ms=latency_ms,
                )
            except _RETRYABLE as exc:
                last_exc = exc
                status = getattr(exc, "status_code", None)
                # Do not retry obvious client auth errors
                if isinstance(exc, APIStatusError) and status is not None and status < 500:
                    if status != 429:
                        log.warning(
                            "llm_fail_fast task=%s provider=%s model=%s status=%s",
                            self.task.task,
                            self.provider.name,
                            self.task.model,
                            status,
                        )
                        raise
                log.warning(
                    "llm_retry task=%s provider=%s model=%s attempt=%s/%s err_type=%s",
                    self.task.task,
                    self.provider.name,
                    self.task.model,
                    attempt,
                    attempts,
                    type(exc).__name__,
                )
                if attempt == attempts:
                    break
                time.sleep(min(2 ** (attempt - 1), 8))
        assert last_exc is not None
        raise last_exc


def create_task_client(
    task_name: str,
    *,
    settings: Settings | None = None,
    http_client: Any | None = None,
) -> LlmClient:
    """Build a client for a named task; fail fast if the provider key is missing."""
    cfg = settings or get_settings()
    providers = load_providers(cfg.config_dir)
    task = load_task(cfg.config_dir, task_name)
    if task.provider not in providers:
        raise ValueError(f"Unknown provider {task.provider!r} for task {task_name!r}")
    provider = providers[task.provider]
    api_key = cfg.api_key_for_env(provider.api_key_env)
    if not api_key:
        raise ValueError(
            f"Missing API key for provider {provider.name!r}: "
            f"set {provider.api_key_env} in the environment"
        )
    system_prompt = read_prompt(task.prompt_file)
    return LlmClient(
        provider=provider,
        task=task,
        api_key=api_key,
        system_prompt=system_prompt,
        http_client=http_client,
    )
