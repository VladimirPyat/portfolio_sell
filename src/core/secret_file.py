"""Проверка файла секретов: обычный файл, не symlink, права только у владельца (0600)."""

from __future__ import annotations

import os
import stat
from pathlib import Path

# World/group bits must be zero (owner read/write only).
_OWNER_ONLY_MASK = 0o077


class SecretFileError(RuntimeError):
    """Небезопасный файл секретов; в сообщении — путь и категория, никогда значения."""

    def __init__(self, path: Path, reason: str) -> None:
        self.path = path
        self.reason = reason
        super().__init__(f"secret env file rejected: path={path} reason={reason}")


def allow_insecure_secret_file(*, process_env: dict[str, str] | None = None) -> bool:
    """Явное разрешение нестрогого режима: `ALLOW_INSECURE_ENV_FILE` или не-prod `APP_ENV`."""
    env = process_env if process_env is not None else dict(os.environ)
    flag = env.get("ALLOW_INSECURE_ENV_FILE", "").strip().lower()
    if flag in {"1", "true", "yes"}:
        return True
    app_env = env.get("APP_ENV", "dev").strip().lower()
    return app_env != "prod"


def inspect_secret_file(path: Path) -> str | None:
    """Вернуть reason (`missing` не сюда), если файл нельзя читать как секрет; иначе `None`.

    Reasons: `not_found` не возвращается (вызывающий сам смотрит exists).
    `symlink` | `not_regular_file` | `permissions` | `unreadable`.
    """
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


def assert_secret_file_safe(
    path: Path,
    *,
    allow_insecure: bool,
) -> None:
    """Если файл есть и небезопасен — `SecretFileError`, кроме явного `allow_insecure`."""
    reason = inspect_secret_file(path)
    if reason is None or reason == "not_found":
        return
    if allow_insecure:
        return
    raise SecretFileError(path, reason)
