"""Shared helpers for Stage 1 chat tests: fake LLM, temp app config, fixture content tree."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

from core.settings import Settings
from llm.client import LlmResponse, LlmUnavailable

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures"
KB_FIXTURE = FIXTURES / "kb_content"
PD_VECTORS = FIXTURES / "pd_vectors.json"
SCENARIOS = FIXTURES / "chat_scenarios.json"

IPV4_RE = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
IPV6_RE = re.compile(r"(?i)(?<![0-9a-f:])(?:[0-9a-f]{1,4}:){2,7}[0-9a-f]{0,4}(?![0-9a-f:])")


@dataclass
class FakeLLM:
    """Implements `ChatModel`: returns queued texts (str/dict) or raises queued exceptions."""

    queue: list[Any] = field(default_factory=list)
    calls: list[dict[str, Any]] = field(default_factory=list)
    model: str = "fake-flash"
    prompt_version: str = "fake_v1"
    default: Any = None

    def push(self, *items: Any) -> FakeLLM:
        self.queue.extend(items)
        return self

    def chat_messages(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool | None = None,
        prompt_vars: Mapping[str, str] | None = None,
    ) -> LlmResponse:
        self.calls.append(
            {"messages": [dict(m) for m in messages], "json_mode": json_mode,
             "prompt_vars": dict(prompt_vars or {})}
        )
        if self.queue:
            item = self.queue.pop(0)
        elif self.default is not None:
            item = self.default
        else:
            raise AssertionError("FakeLLM queue exhausted")
        if isinstance(item, BaseException):
            raise item
        text = item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)
        return LlmResponse(text=text, model=self.model, provider="fake",
                           prompt_version=self.prompt_version, prompt_tokens=11,
                           completion_tokens=7, total_tokens=18, latency_ms=1)


def classify(intent: str = "site_kb", kind: str | None = "faq", tags: list[str] | None = None,
             case: str = "none", reason: str | None = None) -> dict[str, Any]:
    return {"intent": intent, "kind": kind, "tags": tags or [], "case": case,
            "off_topic_reason": reason}


def answer(reply: str = "Ответ по базе.", used_ids: list[str] | None = None,
           answered: bool = True, miss_tag: str | None = None) -> dict[str, Any]:
    return {"answered": answered, "reply": reply, "used_ids": used_ids or [],
            "miss_tag": miss_tag}


UNAVAILABLE = LlmUnavailable("fake provider down")


class Clock:
    """Mutable injectable clock (aware UTC)."""

    def __init__(self, start: datetime | None = None) -> None:
        self.now = start or datetime(2026, 11, 1, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now = self.now + timedelta(**kwargs)


def profile_dict(
    *,
    traces_dir: Path,
    content_dir: Path = KB_FIXTURE,
    chat_limit: int = 20,
    estimate_limit: int = 1,
    site_origin: str = "",
    cors: list[str] | None = None,
    kb_miss_enabled: bool = True,
    ip: dict[str, Any] | None = None,
    chat: dict[str, Any] | None = None,
    kb: dict[str, Any] | None = None,
) -> dict[str, Any]:
    chat_cfg = {
        "max_message_chars": 1000, "history_max_messages": 40, "session_ttl_minutes": 120,
        "max_sessions": 2000, "classifier_window_messages": 2, "answer_window_messages": 10,
        "answer_window_chars": 4000, "miss_registry_ttl_minutes": 1440,
    }
    chat_cfg.update(chat or {})
    kb_cfg = {"content_dir": str(content_dir), "max_entries": 6, "max_related": 4,
              "max_context_chars": 8000, "lead_form_path": "/lead.html"}
    kb_cfg.update(kb or {})
    ip_cfg = {"source": "direct", "trusted_proxies": [], "proxy_header": "X-Forwarded-For"}
    ip_cfg.update(ip or {})
    return {
        "log_level": "INFO",
        "chat_limit_per_day": chat_limit,
        "estimate_limit_per_day": estimate_limit,
        "cors_origins": ["*"] if cors is None else cors,
        "site_origin": site_origin,
        "limits": {"day_timezone": "Europe/Moscow"},
        "chat": chat_cfg,
        "kb": kb_cfg,
        "ip": ip_cfg,
        "traces": {"dir": str(traces_dir), "kb_miss_enabled": kb_miss_enabled,
                   "retention_days": 30},
    }


def write_config(tmp_path: Path, dev: dict[str, Any], prod: dict[str, Any]) -> Path:
    cfg = tmp_path / "config"
    (cfg / "llm").mkdir(parents=True, exist_ok=True)
    for src in (REPO / "config" / "llm").glob("*.yaml"):
        (cfg / "llm" / src.name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    (cfg / "app.yaml").write_text(
        yaml.safe_dump({"dev": dev, "prod": prod}, allow_unicode=True), encoding="utf-8"
    )
    return cfg


def make_settings(tmp_path: Path, *, app_env: str = "dev", **kwargs: Any) -> Settings:
    """Settings with a temp `config/` (app.yaml dev+prod, llm/ copied) and a temp traces dir."""
    traces = kwargs.pop("traces_dir", tmp_path / "traces")
    prod_kwargs = dict(kwargs)
    prod_kwargs.setdefault("site_origin", "https://agents-lab.example")
    origin = str(prod_kwargs["site_origin"]).strip().rstrip("/")
    # Prod CORS must be an explicit non-empty list including site_origin (S3a).
    cors = prod_kwargs.get("cors")
    if not cors or cors == ["*"]:
        prod_kwargs["cors"] = [origin]
    cfg = write_config(tmp_path, profile_dict(traces_dir=traces, **kwargs),
                       profile_dict(traces_dir=traces, **prod_kwargs))
    return Settings(_env_file=None, APP_ENV=app_env, config_dir=cfg)  # type: ignore[call-arg]


def make_app(settings: Settings, classify_llm: FakeLLM, answer_llm: FakeLLM,
             clock: Clock | None = None) -> Any:
    from api.main import ANSWER_TASK, CLASSIFY_TASK, create_app

    fakes = {CLASSIFY_TASK: classify_llm, ANSWER_TASK: answer_llm}
    return create_app(settings, llm_factory=lambda task: fakes[task], clock=clock)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def miss_files(traces_dir: Path) -> list[Path]:
    return sorted((traces_dir / "kb_miss").glob("*.jsonl"))


def all_miss_records(traces_dir: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for path in miss_files(traces_dir):
        out.extend(read_jsonl(path))
    return out


def pd_samples() -> list[dict[str, Any]]:
    data = json.loads(PD_VECTORS.read_text(encoding="utf-8"))
    return list(data["vectors"] if isinstance(data, dict) else data)
