"""Application settings from environment (no secrets in logs)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root: src/core/settings.py → parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[2]


def _optional_env_file() -> str | None:
    """Use .env when readable; ignore when missing or blocked (e.g. sandbox)."""
    path = _REPO_ROOT / ".env"
    try:
        if path.is_file() and os.access(path, os.R_OK):
            return str(path)
    except OSError:
        return None
    return None


class Settings(BaseSettings):
    """Env-backed settings. Provider keys are optional until an engine is created."""

    model_config = SettingsConfigDict(
        env_file=_optional_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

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
    bitrix_event_secret: str | None = Field(default=None, validation_alias="BITRIX_EVENT_SECRET")
    bitrix_webhook_url: str | None = Field(default=None, validation_alias="BITRIX_WEBHOOK_URL")

    # HTTP
    cors_origins: str = Field(default="http://127.0.0.1:5500", validation_alias="CORS_ORIGINS")
    chat_limit_per_day: int = Field(default=20, validation_alias="CHAT_LIMIT_PER_DAY")
    estimate_limit_per_day: int = Field(default=1, validation_alias="ESTIMATE_LIMIT_PER_DAY")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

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
