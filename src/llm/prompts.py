"""Промпты задач: путь, чтение файла, подстановка плейсхолдеров."""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path

from llm.errors import LlmConfigError


def prompt_path(prompt_file: str) -> Path:
    """Абсолютный путь к файлу промпта в `src/llm/prompts/`."""
    return Path(__file__).resolve().parent / "prompts" / prompt_file


def read_prompt(prompt_file: str) -> str:
    """Прочитать текст промпта; отсутствует файл → `LlmConfigError`."""
    path = prompt_path(prompt_file)
    if not path.is_file():
        raise LlmConfigError(f"Prompt not found: {path.name}")
    return path.read_text(encoding="utf-8")


def fill_prompt(template: str, prompt_vars: Mapping[str, str] | None) -> str:
    """Заменить плейсхолдеры `{name}` за один проход; прочие скобки (JSON-примеры) не трогать."""
    if not prompt_vars:
        return template
    pattern = re.compile("|".join(re.escape("{" + name + "}") for name in prompt_vars))
    return pattern.sub(lambda m: prompt_vars[m.group(0)[1:-1]], template)
