"""Env-файл обработчика: `KEY=VALUE`; путь — `LEAD_ENV_FILE` или `<app dir>/.env`.

Переменные процесса имеют приоритет над файлом. Значения никогда не логируются и не печатаются.
Файл секретов: обычный файл (не symlink), права не шире 0600; иначе отказ вне явного
dev-допуска (`ALLOW_INSECURE_ENV_FILE` или `APP_ENV` ≠ prod).
"""

from __future__ import annotations

import os
import stat
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ENV_FILE_VAR = "LEAD_ENV_FILE"
ENV_FILE_NAME = ".env"
ALLOW_INSECURE_VAR = "ALLOW_INSECURE_ENV_FILE"
_EXPORT_PREFIX = "export "
_QUOTES = ("'", '"')
_OWNER_ONLY_MASK = 0o077


class EnvFileError(RuntimeError):
    """Небезопасный env-файл; в сообщении путь и reason, без значений ключей."""

    def __init__(self, path: Path, reason: str) -> None:
        self.path = path
        self.reason = reason
        super().__init__(f"secret env file rejected: path={path} reason={reason}")


@dataclass(frozen=True)
class EnvSnapshot:
    """Итоговое окружение и состояние env-файла (`loaded` / `missing` / `unreadable` / …)."""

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


def _allow_insecure(process_env: Mapping[str, str]) -> bool:
    flag = process_env.get(ALLOW_INSECURE_VAR, "").strip().lower()
    if flag in {"1", "true", "yes"}:
        return True
    return process_env.get("APP_ENV", "dev").strip().lower() != "prod"


def _inspect(path: Path) -> str | None:
    """`None` если файл безопасен; иначе reason. `not_found` если нет файла."""
    try:
        if not path.exists():
            return "not_found"
        if path.is_symlink():
            return "symlink"
        if not path.is_file():
            return "not_regular_file"
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & _OWNER_ONLY_MASK:
            return "permissions"
        if not os.access(path, os.R_OK):
            return "unreadable"
    except OSError:
        return "unreadable"
    return None


def load_environment(app_dir: Path, process_env: Mapping[str, str]) -> EnvSnapshot:
    """Слить env-файл и переменные процесса (процесс побеждает).

    Raises:
        EnvFileError: файл есть, но symlink/не файл/права шире 0600 и нет dev-допуска.
    """
    path = env_file_path(app_dir, process_env)
    file_values: dict[str, str] = {}
    reason = _inspect(path)
    if reason == "not_found":
        status = "missing"
    elif reason is not None:
        if not _allow_insecure(process_env):
            raise EnvFileError(path, reason)
        # Dev allowance: try to read anyway; status reflects the issue category.
        try:
            file_values = parse_env_text(path.read_text(encoding="utf-8"))
            status = f"loaded_insecure:{reason}"
        except (OSError, UnicodeDecodeError):
            status = "unreadable"
    else:
        try:
            file_values = parse_env_text(path.read_text(encoding="utf-8"))
            status = "loaded"
        except (OSError, UnicodeDecodeError):
            status = "unreadable"
    merged = dict(file_values)
    merged.update(process_env)
    return EnvSnapshot(values=merged, file_path=path, file_status=status)
