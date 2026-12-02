"""Настройки приложения: секреты и режим из env, параметры режима из `config/app.yaml` (D-028)."""

from __future__ import annotations

import ipaddress
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.secret_file import (
    SecretFileError,
    allow_insecure_secret_file,
    assert_secret_file_safe,
    inspect_secret_file,
)
from core.yaml_load import load_yaml

# Repo root: src/core/settings.py → parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[2]
APP_CONFIG_FILE = "app.yaml"
PROD_ENV = "prod"


def _optional_env_file() -> str | None:
    """Корневой `.env`, если безопасен; нет файла — норма (только process env).

    Symlink / не обычный файл / права шире 0600 → отказ, кроме явного dev-допуска
    (`ALLOW_INSECURE_ENV_FILE` или `APP_ENV` ≠ prod в process env). Без значений в диагностике.
    """
    path = _REPO_ROOT / ".env"
    try:
        reason = inspect_secret_file(path)
    except OSError:
        return None
    if reason == "not_found":
        return None
    allow = allow_insecure_secret_file()
    if reason is not None:
        if allow:
            # Dev allowance: still load if readable; never log values.
            try:
                if path.is_file() and os.access(path, os.R_OK):
                    return str(path)
            except OSError:
                return None
            return None
        raise SecretFileError(path, reason)
    try:
        assert_secret_file_safe(path, allow_insecure=False)
    except SecretFileError:
        raise
    return str(path)


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LimitsConfig(_Section):
    """Граница суток для соли IP-хеша и дневных счётчиков."""

    day_timezone: str = "Europe/Moscow"

    @field_validator("day_timezone")
    @classmethod
    def _tz_resolvable(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"limits.day_timezone: unknown timezone {value!r}") from exc
        return value


class ChatConfig(_Section):
    """Размеры сообщения, сессии и окон истории для LLM."""

    max_message_chars: int = Field(default=1000, ge=1)
    history_max_messages: int = Field(default=40, ge=1)
    session_ttl_minutes: int = Field(default=120, ge=1)
    max_sessions: int = Field(default=2000, ge=1)
    classifier_window_messages: int = Field(default=2, ge=1)
    answer_window_messages: int = Field(default=10, ge=1)
    answer_window_chars: int = Field(default=4000, ge=1)
    miss_registry_ttl_minutes: int = Field(default=1440, ge=1)
    # Debug only: session_id in the `chat_turn` log lets a miss record be joined to other turns
    # by time (D-004); rejected in prod.
    log_session_id: bool = False


class KbConfig(_Section):
    """База знаний из `content/`."""

    content_dir: str = "content"
    max_entries: int = Field(default=6, ge=1)
    max_related: int = Field(default=4, ge=1)
    max_context_chars: int = Field(default=8000, ge=1)
    lead_form_path: str = "/lead.html"

    @field_validator("lead_form_path")
    @classmethod
    def _root_absolute(cls, value: str) -> str:
        if not value.startswith("/") or value.startswith("//"):
            raise ValueError("kb.lead_form_path must be a root-absolute site path")
        return value


IpSource = Literal["direct", "trusted_proxy", "ru_proxy_hash"]


class IpConfig(_Section):
    """Источник клиентского IP (только для дневных лимитов в памяти)."""

    source: IpSource = "direct"
    trusted_proxies: list[str] = Field(default_factory=list)
    proxy_header: str = "X-Forwarded-For"

    @field_validator("source")
    @classmethod
    def _not_reserved(cls, value: str) -> str:
        if value == "ru_proxy_hash":
            raise ValueError("ip.source 'ru_proxy_hash' is reserved, not implemented in S1")
        return value

    @field_validator("trusted_proxies")
    @classmethod
    def _valid_networks(cls, value: list[str]) -> list[str]:
        for item in value:
            try:
                ipaddress.ip_network(item, strict=False)
            except ValueError as exc:
                raise ValueError(f"ip.trusted_proxies: invalid address {item!r}") from exc
        return value

    @field_validator("proxy_header")
    @classmethod
    def _header_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("ip.proxy_header must not be blank")
        return value.strip()

    @model_validator(mode="after")
    def _trusted_proxy_requires_list(self) -> IpConfig:
        if self.source == "trusted_proxy" and not self.trusted_proxies:
            raise ValueError(
                "ip.source 'trusted_proxy' requires a non-empty ip.trusted_proxies list"
            )
        return self


class TracesConfig(_Section):
    """Журнал KB-промахов (единственное место с текстом пользователя, D-004)."""

    dir: str = "data/traces"
    kb_miss_enabled: bool = True
    retention_days: int = Field(default=30, ge=1)


ClarificationPolicy = Literal["ask_now", "defer_in_kp"]
OutputFormat = Literal["html_blank", "plain_text"]
EstimateVotes = Literal[1, 3]
EstimatePipeline = Literal["composer", "legacy"]


class EstimateConfig(_Section):
    """Параметры оценщика ТЗ (S2a); КП / SSE — с S2b."""

    clarification_policy: ClarificationPolicy = "ask_now"
    output_format: OutputFormat = "html_blank"
    max_clarification_rounds: int = Field(default=1, ge=1)
    max_tz_chars: int = Field(default=12000, ge=1)
    max_answers: int = Field(default=40, ge=1)
    max_answer_chars: int = Field(default=2000, ge=1)
    max_parallel_items: int = Field(default=6, ge=1)
    votes: EstimateVotes = 1
    # Field default legacy keeps older EstimateConfig() test fixtures green;
    # product default is composer via config/app.yaml (both profiles).
    pipeline: EstimatePipeline = "legacy"
    config_dir: str = "config"

    @field_validator("votes", mode="before")
    @classmethod
    def _votes_allowed(cls, value: object) -> int:
        if value == 1 or value == 3:
            return value
        if value in ("1", "3"):
            return int(str(value))
        raise ValueError("estimate.votes must be 1 or 3")


class AppProfile(BaseModel):
    """Профиль режима из `config/app.yaml` (`dev` / `prod`)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    log_level: str
    chat_limit_per_day: int = Field(ge=1)
    estimate_limit_per_day: int = Field(ge=0)
    cors_origins: list[str]
    site_origin: str
    limits: LimitsConfig = Field(default_factory=LimitsConfig)
    chat: ChatConfig = Field(default_factory=ChatConfig)
    kb: KbConfig = Field(default_factory=KbConfig)
    ip: IpConfig = Field(default_factory=IpConfig)
    traces: TracesConfig = Field(default_factory=TracesConfig)
    estimate: EstimateConfig = Field(default_factory=EstimateConfig)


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
    if app_env == PROD_ENV and profile.chat.log_session_id:
        raise AppConfigError(
            f"chat.log_session_id must be false in profile '{PROD_ENV}' of {path} "
            "(debug only, D-004)"
        )
    if app_env == PROD_ENV:
        origin = profile.site_origin.strip().rstrip("/")
        cors = [o.strip().rstrip("/") for o in profile.cors_origins if o and o.strip()]
        if not cors:
            raise AppConfigError(
                f"APP_ENV=prod requires a non-empty cors_origins list in {path} "
                f"(profile '{PROD_ENV}')"
            )
        if origin not in cors:
            raise AppConfigError(
                f"prod cors_origins must include site_origin {origin!r} in {path}"
            )
    # API-001: behind a reverse proxy, `direct` collapses all clients into one rate-limit
    # bucket. Topology (which proxy CIDR) is still an owner decision — warn only.
    if app_env == PROD_ENV and profile.ip.source == "direct":
        import logging

        logging.getLogger(__name__).warning(
            "ip_topology_unset profile=prod ip.source=direct "
            "(set trusted_proxy + trusted_proxies when EU reverse proxy is chosen; "
            "see agent_docs/reports/BLOCKED.md API-001)"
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
    def day_timezone(self) -> ZoneInfo:
        """Часовой пояс суточной границы лимитов и файлов KB-промахов."""
        return ZoneInfo(self._profile.limits.day_timezone)

    @property
    def kb_content_dir(self) -> Path:
        """`kb.content_dir`, относительный путь — от корня репозитория."""
        return self._resolve(self._profile.kb.content_dir)

    @property
    def traces_dir(self) -> Path:
        """`traces.dir`, относительный путь — от корня репозитория."""
        return self._resolve(self._profile.traces.dir)

    def _resolve(self, value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else self.repo_root / path

    @property
    def cors_origins(self) -> list[str]:
        """Эффективный список CORS: prod — `cors_origins` из профиля; dev — как в YAML."""
        if self.app_env == PROD_ENV:
            return [o.strip().rstrip("/") for o in self._profile.cors_origins if o and o.strip()]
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
