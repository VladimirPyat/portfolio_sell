"""Load provider registry and task YAML from config/llm/."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.yaml_load import load_yaml


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    base_url: str
    default_model: str
    api_key_env: str
    models: dict[str, str]


@dataclass(frozen=True)
class TaskConfig:
    task: str
    provider: str
    model: str
    temperature: float
    retries: int
    max_tokens: int
    prompt_file: str


def load_providers(config_dir: Path) -> dict[str, ProviderConfig]:
    raw = load_yaml(config_dir / "llm" / "providers.yaml")
    providers_raw: dict[str, Any] = raw.get("providers") or {}
    out: dict[str, ProviderConfig] = {}
    for name, body in providers_raw.items():
        models = dict(body.get("models") or {})
        out[name] = ProviderConfig(
            name=name,
            base_url=str(body["base_url"]),
            default_model=str(body["default_model"]),
            api_key_env=str(body["api_key_env"]),
            models=models,
        )
    return out


def load_task(config_dir: Path, task_name: str) -> TaskConfig:
    path = config_dir / "llm" / f"{task_name}.yaml"
    raw = load_yaml(path)
    return TaskConfig(
        task=str(raw.get("task") or task_name),
        provider=str(raw["provider"]),
        model=str(raw["model"]),
        temperature=float(raw.get("temperature", 0.2)),
        retries=int(raw.get("retries", 3)),
        max_tokens=int(raw.get("max_tokens", 512)),
        prompt_file=str(raw["prompt"]),
    )


def prompt_path(prompt_file: str) -> Path:
    return Path(__file__).resolve().parent / "prompts" / prompt_file


def read_prompt(prompt_file: str) -> str:
    path = prompt_path(prompt_file)
    if not path.is_file():
        raise FileNotFoundError(f"Prompt not found: {path}")
    return path.read_text(encoding="utf-8")
