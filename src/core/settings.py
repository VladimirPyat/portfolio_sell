"""Настройки приложения: секреты и режим из env, параметры режима из `config/app.yaml` (D-028)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.yaml_load import load_yaml

# Repo root: src/core/settings.py → parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[2]
APP_CONFIG_FILE = "app.yaml"
PROD_ENV = "prod"


def _optional_env_file() -> str | None:
    """Use .env when readable; ignore when missing or blocked (e.g. sandbox)."""
    path = _REPO_ROOT / ".env"
    try:
        if path.is_file() and os.access(path, os.R_OK):
            return str(path)
    except OSError:
        return None
    return None


class AppProfile(BaseModel):
    """Профиль режима из `config/app.yaml` (`dev` / `prod`)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    log_level: str
    chat_limit_per_day: int
    estimate_limit_per_day: int
    cors_origins: list[str]
    site_origin: str


class AppConfigError(RuntimeError):
    """Ошибка профиля режима (не ValueError: pydantic не оборачивает её вместе с env-значениями)."""


def load_app_profile(config_dir: Path, app_env: str) -> AppProfile:
    """Загрузить профиль `app_env`; в prod пустой `site_origin` — ошибка старта."""
    path = config_dir / APP_CONFIG_FILE
    try:
        data = load_yaml(path)
        if not isinstance(data, dict) or app_env not in data:
            raise ValueError(f"profile '{app_env}' not found")
        profile = AppProfile.model_validate(data[app_env])
    except (OSError, ValueError) as exc:
        raise AppConfigError(f"{path}: {exc}") from None
    if app_env == PROD_ENV and not profile.site_origin.strip():
        raise AppConfigError(
            f"APP_ENV=prod requires a non-empty site_origin in {path} (profile '{PROD_ENV}')"
        )
    return profile


class Settings(BaseSettings):
    """Env-backed settings. Provider keys are optional until an engine is created."""

    model_config = SettingsConfigDict(
        env_file=_optional_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Mode (dev | prod); tunables of the mode live in config/app.yaml
    app_env: Literal["dev", "prod"] = Field(default="dev", validation_alias="APP_ENV")

    # Paths
    repo_root: Path = Field(default=_REPO_ROOT)
    config_dir: Path = Field(default=_REPO_ROOT / "config")

    # LLM keys (names only in .env.example; values never logged)
    openai_api_key: str | None = Field(default=None, validation_alias="OPENAI_API_KEY")
    gemini_api_key: str | None = Field(default=None, validation_alias="GEMINI_API_KEY")
    qwen_api_key: str | None = Field(default=None, validation_alias="QWEN_API_KEY")
    deepseek_api_key: str | None = Field(default=None, validation_alias="DEEPSEEK_API_KEY")
    nvidia_api_key: str | None = Field(default=None, validation_alias="NVIDIA_API_KEY")
    yandex_api_key: str | None = Field(default=None, validation_alias="YANDEX_API_KEY")
    serper_api_key: str | None = Field(default=None, validation_alias="SERPER_API_KEY")

    # Later stages (empty OK in S0)
    telegram_bot_token: str | None = Field(default=None, validation_alias="TELEGRAM_BOT_TOKEN")

    _profile: AppProfile = PrivateAttr()

    @model_validator(mode="after")
    def _load_profile(self) -> Settings:
        self._profile = load_app_profile(self.config_dir, self.app_env)
        return self

    @property
    def profile(self) -> AppProfile:
        """Активный профиль `config/app.yaml`."""
        return self._profile

    @property
    def log_level(self) -> str:
        return self._profile.log_level

    @property
    def chat_limit_per_day(self) -> int:
        return self._profile.chat_limit_per_day

    @property
    def estimate_limit_per_day(self) -> int:
        return self._profile.estimate_limit_per_day

    @property
    def cors_origins(self) -> list[str]:
        """Эффективный список CORS: prod — только `site_origin`, dev — из профиля."""
        if self.app_env == PROD_ENV:
            return [self._profile.site_origin.strip().rstrip("/")]
        return list(self._profile.cors_origins)

    def api_key_for_env(self, env_name: str) -> str | None:
        """Return key value for a provider env var name, or None if unset/blank."""
        mapping = {
            "OPENAI_API_KEY": self.openai_api_key,
            "GEMINI_API_KEY": self.gemini_api_key,
            "QWEN_API_KEY": self.qwen_api_key,
            "DEEPSEEK_API_KEY": self.deepseek_api_key,
            "NVIDIA_API_KEY": self.nvidia_api_key,
            "YANDEX_API_KEY": self.yandex_api_key,
            "SERPER_API_KEY": self.serper_api_key,
        }
        value = mapping.get(env_name)
        if value is None or not str(value).strip():
            return None
        return str(value).strip()


@lru_cache
def get_settings() -> Settings:
    return Settings()
