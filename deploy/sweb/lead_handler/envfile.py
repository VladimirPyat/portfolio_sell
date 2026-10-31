"""Env-файл обработчика: `KEY=VALUE`; путь — `LEAD_ENV_FILE` или `<app dir>/.env`.

Переменные процесса имеют приоритет над файлом. Значения никогда не логируются и не печатаются.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ENV_FILE_VAR = "LEAD_ENV_FILE"
ENV_FILE_NAME = ".env"
_EXPORT_PREFIX = "export "
_QUOTES = ("'", '"')


@dataclass(frozen=True)
class EnvSnapshot:
    """Итоговое окружение и состояние env-файла (`loaded` / `missing` / `unreadable`)."""

    values: dict[str, str]
    file_path: Path
    file_status: str


def parse_env_text(text: str) -> dict[str, str]:
    """Разобрать строки `KEY=VALUE`; пустые и `#`-строки пропускаются, кавычки снимаются."""
    result: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(_EXPORT_PREFIX):
            line = line[len(_EXPORT_PREFIX) :].lstrip()
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in _QUOTES:
            value = value[1:-1]
        result[key] = value
    return result


def env_file_path(app_dir: Path, process_env: Mapping[str, str]) -> Path:
    """Путь к env-файлу: `LEAD_ENV_FILE`, иначе `<app dir>/.env`."""
    override = process_env.get(ENV_FILE_VAR, "").strip()
    return Path(override) if override else app_dir / ENV_FILE_NAME


def load_environment(app_dir: Path, process_env: Mapping[str, str]) -> EnvSnapshot:
    """Слить env-файл и переменные процесса (процесс побеждает)."""
    path = env_file_path(app_dir, process_env)
    file_values: dict[str, str] = {}
    if not path.is_file():
        status = "missing"
    else:
        try:
            file_values = parse_env_text(path.read_text(encoding="utf-8"))
            status = "loaded"
        except (OSError, UnicodeDecodeError):
            status = "unreadable"
    merged = dict(file_values)
    merged.update(process_env)
    return EnvSnapshot(values=merged, file_path=path, file_status=status)
