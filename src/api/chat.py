"""Маршруты чата: `POST /chat`, `POST /chat/miss/{miss_id}/form_sent` (http_api.md).

Предполагается один worker uvicorn: сессии, лимиты и реестр промахов живут в памяти процесса.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, field_validator

from api.client_ip import resolve_client_ip
from assistant import Assistant
from core.logging_setup import get_logger
from core.settings import AppProfile
from guard import DailyLimiter, check_size, redact_text
from llm.errors import (
    LlmConfigError,
    LlmError,
    LlmProviderRejected,
    LlmResponseInvalid,
    LlmTransportError,
)

log = get_logger(__name__)

router = APIRouter()

SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MISS_ID_RE = re.compile(r"^m_[A-Za-z0-9_-]{12}$")
CHAT_OP = "chat"


@dataclass(frozen=True)
class ChatDeps:
    """Собирается в `create_app` на старте и кладётся в `app.state.chat`."""

    assistant: Assistant
    limiter: DailyLimiter
    profile: AppProfile


def _session_or_none(value: Any) -> str | None:
    if isinstance(value, str) and SESSION_ID_RE.fullmatch(value):
        return value
    return None


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str
    session_id: str | None = None

    @field_validator("session_id", mode="before")
    @classmethod
    def _session_id(cls, value: Any) -> str | None:
        """Bad shape → treated as absent (a new session is issued)."""
        return _session_or_none(value)


class FormSentRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    session_id: str


def _error(status: int, code: str, **extra: Any) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": code, **extra})


def _deps(request: Request) -> ChatDeps:
    deps: ChatDeps = request.app.state.chat
    return deps


def _map_llm_error(exc: LlmError) -> tuple[int, str]:
    """Публичный код без деталей провайдера: только retryable transport → 503."""
    if isinstance(exc, LlmTransportError):
        return 503, "provider_unavailable"
    # Config / permanent rejection / invalid structured output → internal (no provider leak).
    if isinstance(exc, (LlmConfigError, LlmProviderRejected, LlmResponseInvalid)):
        return 500, "internal"
    return 500, "internal"


@router.post("/chat")
def chat(body: ChatRequest, request: Request) -> JSONResponse:
    """Принять одно сообщение; лимит и редакция на сервере; ответ ассистента или код ошибки."""
    deps = _deps(request)
    ip = resolve_client_ip(request, deps.profile.ip)
    size_error = check_size(body.message, deps.profile.chat.max_message_chars)
    if size_error == "empty":
        return _error(400, "empty")
    if size_error == "too_long":
        return _error(413, "too_long")
    limit = deps.limiter.check_and_count(ip, CHAT_OP)
    if not limit.allowed:
        return _error(429, "limit_chat", chat_left=0)
    chat_left = limit.left
    text = redact_text(body.message.strip()).text_redacted
    session_id: str | None = None
    try:
        session_id = deps.assistant.sessions.ensure(body.session_id)
        result = deps.assistant.handle(session_id, text)
    except LlmError as exc:
        status, code = _map_llm_error(exc)
        log.warning("chat_error code=%s llm_code=%s", code, exc.code)
        if code == "provider_unavailable":
            return _error(status, code, chat_left=chat_left, session_id=session_id)
        return _error(status, code)
    except Exception as exc:
        # Mapped to `internal`; only the class name is logged (messages may carry user text).
        log.error("chat_error code=internal err_type=%s", type(exc).__name__)
        return _error(500, "internal")
    content: dict[str, Any] = {
        "reply": result.reply,
        "intent": result.intent,
        "action": result.action,
        "chat_left": chat_left,
        "session_id": result.session_id,
    }
    if result.intent == "site_kb" and result.kind is not None:
        content["kind"] = result.kind
    if result.action == "feedback_form" and result.miss_id is not None:
        content["miss_id"] = result.miss_id
    return JSONResponse(status_code=200, content=content)


@router.post("/chat/miss/{miss_id}/form_sent")
def form_sent(miss_id: str, body: FormSentRequest, request: Request) -> JSONResponse:
    """Идемпотентная отметка, что вопрос из промаха ушёл через форму заявки."""
    deps = _deps(request)
    session_id = _session_or_none(body.session_id)
    if not MISS_ID_RE.fullmatch(miss_id) or session_id is None:
        return _error(404, "not_found")
    if not deps.assistant.mark_form_sent(miss_id, session_id):
        return _error(404, "not_found")
    return JSONResponse(status_code=200, content={"ok": True})
