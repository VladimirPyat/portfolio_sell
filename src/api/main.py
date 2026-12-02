"""FastAPI-приложение: `GET /health`, `POST /chat` (estimate — отдельный mock/KP процесс).

Состояние (сессии, лимиты, реестр промахов) — в памяти одного процесса: запускать с одним
worker uvicorn и с `--no-access-log` (свой access-лог без IP — `api.access_log`).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.access_log import AccessLogMiddleware
from api.chat import CHAT_OP, ChatDeps, router
from assistant import Assistant, MissLog, MissRegistry, SessionStore, Templates
from core.logging_setup import get_logger, setup_logging
from core.settings import PROD_ENV, Settings, get_settings
from guard import DailyLimiter
from kb import KnowledgeBase, RetrieveLimits
from kb.loader import ASSISTANT_FILE
from llm.errors import LlmConfigError
from llm.factory import LazyTaskClient, check_task_ready, require_tasks_ready
from llm.ports import ChatModel

log = get_logger(__name__)

CLASSIFY_TASK = "assistant_classify"
ANSWER_TASK = "assistant_answer"
ESTIMATE_OP = "estimate"
STARTUP_LLM_TASKS = (CLASSIFY_TASK, ANSWER_TASK)

LlmFactory = Callable[[str], ChatModel]
Clock = Callable[[], datetime]


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _build_chat(settings: Settings, llm_factory: LlmFactory | None, clock: Clock) -> ChatDeps:
    """Собрать KB, шаблоны, хранилища, лимитер и ассистента; ошибки контента — падение на старте."""
    profile = settings.profile
    kb = KnowledgeBase.load(
        settings.kb_content_dir,
        profile.kb.lead_form_path,
        limits=RetrieveLimits(
            max_entries=profile.kb.max_entries,
            max_related=profile.kb.max_related,
            max_context_chars=profile.kb.max_context_chars,
        ),
    )
    log.info("kb_loaded %s", json.dumps(kb.report()))
    templates = Templates.load(
        settings.kb_content_dir / "site" / ASSISTANT_FILE, profile.kb.lead_form_path
    )
    if llm_factory is None:
        if settings.app_env == PROD_ENV:
            # Static misconfig must not become a first-request 503 in production (LLM-002).
            require_tasks_ready(STARTUP_LLM_TASKS, settings)
        else:
            for task in STARTUP_LLM_TASKS:
                reason = check_task_ready(task, settings)
                if reason is not None:
                    log.warning("llm_task_not_ready task=%s reason=%s", task, reason)

        def default_factory(task_name: str) -> ChatModel:
            return LazyTaskClient(task_name, settings)

        llm_factory = default_factory
    chat_cfg = profile.chat
    assistant = Assistant(
        kb,
        templates,
        SessionStore(
            max_messages=chat_cfg.history_max_messages,
            ttl=timedelta(minutes=chat_cfg.session_ttl_minutes),
            max_sessions=chat_cfg.max_sessions,
            clock=clock,
        ),
        MissRegistry(ttl=timedelta(minutes=chat_cfg.miss_registry_ttl_minutes), clock=clock),
        MissLog(
            traces_dir=settings.traces_dir,
            tz=settings.day_timezone,
            enabled=profile.traces.kb_miss_enabled,
            clock=clock,
        ),
        llm_factory(CLASSIFY_TASK),
        llm_factory(ANSWER_TASK),
        settings,
        clock=clock,
    )
    limiter = DailyLimiter(
        {CHAT_OP: profile.chat_limit_per_day, ESTIMATE_OP: profile.estimate_limit_per_day},
        settings.day_timezone,
        clock,
    )
    return ChatDeps(assistant=assistant, limiter=limiter, profile=profile)


def create_app(
    settings: Settings | None = None,
    *,
    llm_factory: LlmFactory | None = None,
    clock: Clock | None = None,
) -> FastAPI:
    """Собрать приложение; CORS, лимиты, KB и логи — из профиля режима (`APP_ENV`).

    Raises:
        LlmConfigError: в prod задачи LLM не готовы (нет ключа / битый YAML / промпт).
        AppConfigError: профиль `config/app.yaml` невалиден.
    """
    cfg = settings or get_settings()
    setup_logging(cfg.log_level)

    application = FastAPI(title="portfolio_sell", version="0.2.0")
    try:
        application.state.chat = _build_chat(cfg, llm_factory, clock or _utc_now)
    except LlmConfigError:
        log.error("llm_startup_failed env=%s", cfg.app_env)
        raise
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    application.add_middleware(AccessLogMiddleware)

    @application.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        """422 → 400 `invalid`; input is never echoed."""
        return JSONResponse(status_code=400, content={"error": "invalid"})

    @application.get("/health")
    def health() -> dict[str, str]:
        """Liveness JSON — no secrets, no dependency probes."""
        return {"status": "ok"}

    application.include_router(router)
    return application


app = create_app()
