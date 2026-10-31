"""Конфиг обработчика: профили `dev` / `prod` из `lead_config.json` + переопределения env.

Переопределение ключа: `LEAD_<KEY_UPPER>` (тип приводится к типу ключа в профиле).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CONFIG_FILE = "lead_config.json"
APP_ENV_VAR = "APP_ENV"
DEFAULT_APP_ENV = "dev"
PROD_ENV = "prod"
PROFILES = ("dev", "prod")
OVERRIDE_PREFIX = "LEAD_"

SMTP_USER_VAR = "LEAD_SMTP_USER"
SMTP_PASSWORD_VAR = "LEAD_SMTP_PASSWORD"
MAIL_TO_VAR = "LEAD_MAIL_TO"
REQUIRED_ENV_KEYS = (SMTP_USER_VAR, SMTP_PASSWORD_VAR, MAIL_TO_VAR)

SPOOL_SUBDIR = "spool"
RATELIMIT_SUBDIR = "ratelimit"
META_LOG_FILE = "meta.log"

_TRUE = frozenset({"1", "true", "yes", "on"})
_FALSE = frozenset({"0", "false", "no", "off", ""})

# Config key → expected type; every key must be present in each profile.
KEY_TYPES: dict[str, type] = {
    "smtp_host": str,
    "smtp_port": int,
    "smtp_timeout_s": int,
    "limit_per_day": int,
    "min_fill_seconds": int,
    "max_form_age_hours": int,
    "spool_retention_days": int,
    "spool_max_files": int,
    "flush_batch": int,
    "allowed_origins": list,
    "site_origin": str,
    "require_https": bool,
    "name_max": int,
    "message_max": int,
    "contact_max": int,
    "email_max": int,
    "phone_digits_min": int,
    "phone_digits_max": int,
    "max_body_bytes": int,
    "state_dir": str,
    "log_level": str,
}


class ConfigError(Exception):
    """Ошибка конфига; `key` — имя ключа (без значения) для мета-лога."""

    def __init__(self, message: str, key: str | None = None) -> None:
        super().__init__(message)
        self.key = key


@dataclass(frozen=True)
class LeadConfig:
    """Действующий профиль. `state_dir` уже разрешён относительно каталога приложения."""

    profile: str
    smtp_host: str
    smtp_port: int
    smtp_timeout_s: int
    limit_per_day: int
    min_fill_seconds: int
    max_form_age_hours: int
    spool_retention_days: int
    spool_max_files: int
    flush_batch: int
    allowed_origins: tuple[str, ...]
    site_origin: str
    require_https: bool
    name_max: int
    message_max: int
    contact_max: int
    email_max: int
    phone_digits_min: int
    phone_digits_max: int
    max_body_bytes: int
    state_dir: Path
    log_level: str

    @property
    def is_prod(self) -> bool:
        return self.profile == PROD_ENV

    @property
    def spool_dir(self) -> Path:
        return self.state_dir / SPOOL_SUBDIR

    @property
    def ratelimit_dir(self) -> Path:
        return self.state_dir / RATELIMIT_SUBDIR

    @property
    def meta_log_path(self) -> Path:
        return self.state_dir / META_LOG_FILE


def active_profile(env: Mapping[str, str]) -> str:
    """Имя профиля из `APP_ENV` (по умолчанию `dev`); иное значение — ошибка."""
    value = env.get(APP_ENV_VAR, "").strip() or DEFAULT_APP_ENV
    if value not in PROFILES:
        raise ConfigError(f"{APP_ENV_VAR} must be one of {PROFILES}", key=APP_ENV_VAR)
    return value


def missing_required_keys(env: Mapping[str, str]) -> list[str]:
    """Имена обязательных env-ключей, которые не заданы (значения не возвращаются)."""
    return [key for key in REQUIRED_ENV_KEYS if not env.get(key, "").strip()]


def _check_type(key: str, value: Any, expected: type) -> Any:
    if expected is int:
        ok = isinstance(value, int) and not isinstance(value, bool)
    elif expected is list:
        ok = isinstance(value, list) and all(isinstance(item, str) for item in value)
    else:
        ok = isinstance(value, expected)
    if not ok:
        raise ConfigError(f"config key '{key}' must be {expected.__name__}", key=key)
    return value


def _coerce(key: str, raw: str, expected: type) -> Any:
    text = raw.strip()
    if expected is bool:
        lowered = text.lower()
        if lowered in _TRUE:
            return True
        if lowered in _FALSE:
            return False
        raise ConfigError(f"override for '{key}' must be boolean", key=key)
    if expected is int:
        try:
            return int(text)
        except ValueError:
            raise ConfigError(f"override for '{key}' must be integer", key=key) from None
    if expected is list:
        return [item.strip() for item in text.split(",") if item.strip()]
    return text


def load_config(app_dir: Path, env: Mapping[str, str]) -> LeadConfig:
    """Прочитать `<app dir>/lead_config.json`, взять профиль `APP_ENV`, применить `LEAD_<KEY>`."""
    profile = active_profile(env)
    path = app_dir / CONFIG_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"{CONFIG_FILE} unreadable: {type(exc).__name__}") from None
    section = data.get(profile) if isinstance(data, dict) else None
    if not isinstance(section, dict):
        raise ConfigError(f"{CONFIG_FILE}: profile '{profile}' missing", key=profile)
    unknown = sorted(set(section) - set(KEY_TYPES))
    if unknown:
        raise ConfigError(f"{CONFIG_FILE}: unknown key '{unknown[0]}'", key=unknown[0])

    values: dict[str, Any] = {}
    for key, expected in KEY_TYPES.items():
        if key not in section:
            raise ConfigError(f"{CONFIG_FILE}: key '{key}' missing in '{profile}'", key=key)
        value = _check_type(key, section[key], expected)
        override = env.get(OVERRIDE_PREFIX + key.upper())
        if override is not None:
            value = _coerce(key, override, expected)
        values[key] = value

    state_dir = Path(values.pop("state_dir"))
    if not state_dir.is_absolute():
        state_dir = app_dir / state_dir
    origins = tuple(origin.rstrip("/") for origin in values.pop("allowed_origins"))
    values["site_origin"] = str(values["site_origin"]).strip().rstrip("/")
    return LeadConfig(profile=profile, state_dir=state_dir, allowed_origins=origins, **values)
