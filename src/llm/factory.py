"""Композиция: фабрика task-клиента, ленивая обёртка, проверка готовности на старте."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from core.logging_setup import get_logger
from core.settings import Settings, get_settings
from llm.adapter import LlmClient
from llm.config import load_providers, load_task
from llm.errors import LlmConfigError
from llm.ports import LlmResponse
from llm.prompts import read_prompt

log = get_logger(__name__)


def create_task_client(
    task_name: str,
    *,
    settings: Settings | None = None,
    http_client: Any | None = None,
) -> LlmClient:
    """Собрать адаптер для именованной задачи; нет ключа / битый конфиг → `LlmConfigError`."""
    cfg = settings or get_settings()
    try:
        providers = load_providers(cfg.config_dir)
        task = load_task(cfg.config_dir, task_name)
    except LlmConfigError:
        raise
    if task.provider not in providers:
        raise LlmConfigError(f"Unknown provider {task.provider!r} for task {task_name!r}")
    provider = providers[task.provider]
    try:
        model = provider.resolve_model(task.model)
    except LlmConfigError:
        raise
    api_key = cfg.api_key_for_env(provider.api_key_env)
    if not api_key:
        raise LlmConfigError(
            f"Missing API key for provider {provider.name!r}: "
            f"set {provider.api_key_env} in the environment"
        )
    system_prompt = read_prompt(task.prompt_file)
    return LlmClient(
        provider=provider,
        task=task,
        api_key=api_key,
        system_prompt=system_prompt,
        model=model,
        http_client=http_client,
    )


class LazyTaskClient:
    """Создаёт task-клиент при первом вызове (удобно в dev без ключей на старте).

    Ошибка конфигурации на вызове → `LlmConfigError` (не маскируется под транспорт).
    В prod предпочитайте `require_tasks_ready` на старте.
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
            except LlmConfigError as exc:
                log.error(
                    "llm_not_configured task=%s err_type=%s code=%s",
                    self.task_name,
                    type(exc).__name__,
                    exc.code,
                )
                raise
        return self._client.chat_messages(messages, json_mode=json_mode, prompt_vars=prompt_vars)


def check_task_ready(task_name: str, settings: Settings) -> str | None:
    """Проба старта: `None`, если YAML/промпт/ключ на месте; иначе короткий reason-код."""
    try:
        providers = load_providers(settings.config_dir)
        task = load_task(settings.config_dir, task_name)
        read_prompt(task.prompt_file)
    except LlmConfigError as exc:
        return type(exc).__name__
    except (OSError, ValueError, KeyError) as exc:
        return type(exc).__name__
    provider = providers.get(task.provider)
    if provider is None:
        return "unknown_provider"
    try:
        provider.resolve_model(task.model)
    except LlmConfigError:
        return "LlmConfigError"
    if not settings.api_key_for_env(provider.api_key_env):
        return f"missing_key:{provider.api_key_env}"
    return None


def require_tasks_ready(task_names: Sequence[str], settings: Settings) -> None:
    """Fail-fast для prod: любая статическая misconfig → `LlmConfigError`."""
    problems: list[str] = []
    for name in task_names:
        reason = check_task_ready(name, settings)
        if reason is not None:
            problems.append(f"{name}:{reason}")
    if problems:
        raise LlmConfigError(
            "LLM tasks not ready: " + ", ".join(problems)
        )
