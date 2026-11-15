"""Схемы и загрузка `config/llm/` (провайдеры и задачи); без секретов и без SDK."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.yaml_load import load_yaml
from llm.errors import LlmConfigError

ResponseFormat = Literal["text", "json_object"]
_RESPONSE_FORMATS: frozenset[str] = frozenset({"text", "json_object"})
DEFAULT_TIMEOUT_S = 30.0


class ProviderConfig(BaseModel):
    """Запись провайдера из `providers.yaml` (URL, env-имя ключа, алиасы моделей)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    base_url: str
    default_model: str
    api_key_env: str
    models: dict[str, str] = Field(default_factory=dict)

    @field_validator("base_url", "default_model", "api_key_env")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value.strip()

    def resolve_model(self, model: str) -> str:
        """Разрешить алиас из `models` или вернуть id как есть; неизвестный алиас → ошибка.

        Если словарь `models` пуст — любой непустой id допускается (явный id в task YAML).
        Иначе `model` должен быть ключом алиаса, значением алиаса или `default_model`.
        """
        raw = model.strip()
        if not raw:
            raise LlmConfigError(f"provider {self.name!r}: empty model id")
        if raw in self.models:
            return self.models[raw]
        if not self.models:
            return raw
        allowed = set(self.models.values()) | {self.default_model}
        if raw in allowed:
            return raw
        raise LlmConfigError(
            f"provider {self.name!r}: model {raw!r} is not default_model or an alias/value "
            f"in models"
        )


class TaskConfig(BaseModel):
    """Задача из `config/llm/<task>.yaml` (провайдер, модель, ретраи, промпт, формат)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task: str
    provider: str
    model: str
    temperature: float = 0.2
    retries: int = Field(default=3, ge=1)
    max_tokens: int = Field(default=512, ge=1)
    prompt_file: str
    response_format: ResponseFormat = "text"
    timeout_s: float = Field(default=DEFAULT_TIMEOUT_S, gt=0)

    @property
    def prompt_version(self) -> str:
        """Стем файла промпта, например `assistant_classify_v1`."""
        return Path(self.prompt_file).stem

    @model_validator(mode="after")
    def _fields_non_blank(self) -> Self:
        for name in ("task", "provider", "model", "prompt_file"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} must not be blank")
        return self


def load_providers(config_dir: Path) -> dict[str, ProviderConfig]:
    """Загрузить реестр провайдеров; битый YAML/поля → `LlmConfigError`."""
    path = config_dir / "llm" / "providers.yaml"
    try:
        raw = load_yaml(path)
    except (OSError, ValueError) as exc:
        raise LlmConfigError(f"{path}: {exc}") from exc
    providers_raw: dict[str, Any] = raw.get("providers") or {}
    out: dict[str, ProviderConfig] = {}
    for name, body in providers_raw.items():
        if not isinstance(body, dict):
            raise LlmConfigError(f"{path}: provider {name!r} must be a mapping")
        try:
            out[name] = ProviderConfig(
                name=name,
                base_url=str(body["base_url"]),
                default_model=str(body["default_model"]),
                api_key_env=str(body["api_key_env"]),
                models=dict(body.get("models") or {}),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise LlmConfigError(f"{path}: provider {name!r}: {exc}") from exc
    return out


def load_task(config_dir: Path, task_name: str) -> TaskConfig:
    """Загрузить task YAML; неверный `response_format` / `timeout_s` → `LlmConfigError`."""
    path = config_dir / "llm" / f"{task_name}.yaml"
    try:
        raw = load_yaml(path)
    except (OSError, ValueError) as exc:
        raise LlmConfigError(f"{path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise LlmConfigError(f"{path}: root must be a mapping")
    response_format = str(raw.get("response_format", "text"))
    if response_format not in _RESPONSE_FORMATS:
        raise LlmConfigError(f"{path}: response_format must be one of {sorted(_RESPONSE_FORMATS)}")
    try:
        return TaskConfig(
            task=str(raw.get("task") or task_name),
            provider=str(raw["provider"]),
            model=str(raw["model"]),
            temperature=float(raw.get("temperature", 0.2)),
            retries=int(raw.get("retries", 3)),
            max_tokens=int(raw.get("max_tokens", 512)),
            prompt_file=str(raw["prompt"]),
            response_format=response_format,  # type: ignore[arg-type]
            timeout_s=float(raw.get("timeout_s", DEFAULT_TIMEOUT_S)),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise LlmConfigError(f"{path}: {exc}") from exc
