"""OpenAI-compatible transport with retries; task factory by name."""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol, cast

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


class LlmUnavailable(RuntimeError):
    """Provider failed after retries or rejected the call; api → `provider_unavailable`."""


@dataclass(frozen=True)
class LlmResponse:
    text: str
    model: str
    provider: str
    prompt_version: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    latency_ms: int


class ChatModel(Protocol):
    """What callers (assistant) need from a task client; fakes in tests implement the same."""

    def chat_messages(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool | None = None,
        prompt_vars: Mapping[str, str] | None = None,
    ) -> LlmResponse: ...


def fill_prompt(template: str, prompt_vars: Mapping[str, str] | None) -> str:
    """Replace `{name}` placeholders in one pass; other braces (JSON examples) stay untouched."""
    if not prompt_vars:
        return template
    pattern = re.compile("|".join(re.escape("{" + name + "}") for name in prompt_vars))
    return pattern.sub(lambda m: prompt_vars[m.group(0)[1:-1]], template)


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
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.provider = provider
        self.task = task
        self.system_prompt = system_prompt
        self._sleep = sleep
        # SDK retries off: `task.retries` is the only retry loop (llm_layer.md §Errors).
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
        """Send one user turn; log sizes/tokens only (never message bodies)."""
        return self.chat_messages([{"role": "user", "content": user_text}])

    def chat_messages(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool | None = None,
        prompt_vars: Mapping[str, str] | None = None,
    ) -> LlmResponse:
        """System prompt (placeholders filled) + `messages`; JSON mode from task YAML by default.

        Retries transient errors; after exhaustion (or a non-retryable 4xx) raises `LlmUnavailable`.
        Logs sizes, tokens, latency, task, model, prompt version — never message bodies.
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
                    model=self.task.model,
                    messages=payload,
                    temperature=self.task.temperature,
                    max_tokens=self.task.max_tokens,
                    **extra,
                )
            except _RETRYABLE as exc:
                status = getattr(exc, "status_code", None)
                # Do not retry obvious client errors (auth, bad request)
                if isinstance(exc, APIStatusError) and status is not None and status < 500:
                    if status != 429:
                        log.warning(
                            "llm_fail_fast task=%s provider=%s model=%s status=%s",
                            self.task.task,
                            self.provider.name,
                            self.task.model,
                            status,
                        )
                        raise LlmUnavailable(f"provider rejected the call (HTTP {status})") from exc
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
                    raise LlmUnavailable(f"provider unavailable after {attempts} attempts") from exc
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
                self.task.model,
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
                model=self.task.model,
                provider=self.provider.name,
                prompt_version=self.task.prompt_version,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_ms=latency_ms,
            )
        raise LlmUnavailable("provider unavailable")  # unreachable: loop returns or raises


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


class LazyTaskClient:
    """Creates the task client on first use, so the app starts without provider keys.

    A missing key / broken task config at call time → `LlmUnavailable` (logged by task name and
    error class only); no fallback to another provider.
    """

    def __init__(self, task_name: str, settings: Settings) -> None:
        self.task_name = task_name
        self._settings = settings
        self._client: LlmClient | None = None

    def chat_messages(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool | None = None,
        prompt_vars: Mapping[str, str] | None = None,
    ) -> LlmResponse:
        if self._client is None:
            try:
                self._client = create_task_client(self.task_name, settings=self._settings)
            except (ValueError, OSError, KeyError) as exc:
                log.error(
                    "llm_not_configured task=%s err_type=%s", self.task_name, type(exc).__name__
                )
                raise LlmUnavailable(f"task {self.task_name!r} is not configured") from exc
        return self._client.chat_messages(messages, json_mode=json_mode, prompt_vars=prompt_vars)


def check_task_ready(task_name: str, settings: Settings) -> str | None:
    """Startup probe: None when the task YAML, prompt and provider key are in place; else reason."""
    try:
        providers = load_providers(settings.config_dir)
        task = load_task(settings.config_dir, task_name)
        read_prompt(task.prompt_file)
    except (ValueError, OSError, KeyError) as exc:
        return type(exc).__name__
    provider = providers.get(task.provider)
    if provider is None:
        return "unknown_provider"
    if not settings.api_key_for_env(provider.api_key_env):
        return f"missing_key:{provider.api_key_env}"
    return None
