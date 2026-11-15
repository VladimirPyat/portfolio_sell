"""Конвейер одного сообщения: classify → (answer) → маршрут (assistant.md §Pipeline).

На вход — уже проверенный по размеру, учтённый в лимите и редактированный `guard` текст.
В логах только метаданные хода (`chat_turn`); текст пользователя — только в KB-miss JSONL.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Iterable, Mapping
from datetime import UTC, datetime
from typing import TypeVar

from pydantic import BaseModel

from assistant.misses import MissLog, MissRegistry, new_miss_id
from assistant.schemas import AnswerOut, ChatResult, ClassifyOut, TurnMeta
from assistant.sessions import Message, SessionStore
from assistant.templates import Templates
from core.logging_setup import get_logger
from core.settings import ChatConfig, Settings
from kb import KnowledgeBase, Retrieval
from kb.loader import LEAD_FORM_ALIASES
from llm.errors import LlmError, LlmResponseInvalid
from llm.ports import ChatModel, LlmResponse
from llm.structured import REPAIR_MESSAGE, call_json_with_repair, parse_json_model

log = get_logger(__name__)

# Re-export for tests / callers that historically imported from this module.
__all__ = [
    "Assistant",
    "REPAIR_MESSAGE",
    "build_user_block",
    "filter_reply_links",
    "parse_json_model",
]

_DELIMITER_TAG = re.compile(r"</?\s*(?:history|user_message)\s*>", re.I)
_MD_LINK = re.compile(r"\[([^\]\n]*)\]\(([^)\s]*)\)")
_BARE_URL = re.compile(r"([ \t]*)(https?://[^\s<>\"'()\[\]]+)")
_TRAILING_PUNCT = ".,;:!?"
_KEEP_OPEN, _KEEP_CLOSE = "\ue000", "\ue001"

M = TypeVar("M", bound=BaseModel)


def _neutralize(text: str) -> str:
    """User text must not close or open our delimiter blocks."""
    return _DELIMITER_TAG.sub(lambda m: m.group(0).replace("<", "‹").replace(">", "›"), text)


def build_user_block(history: Iterable[Message], text: str) -> str:
    """History and the current message as delimited data blocks (never inside instructions)."""
    lines = ["<history>"]
    lines += [f"{m.role}: {_neutralize(m.text)}" for m in history]
    lines += ["</history>", "<user_message>", _neutralize(text), "</user_message>"]
    return "\n".join(lines)


def filter_reply_links(reply: str, allowed: Iterable[str], lead_form_path: str) -> str:
    """Keep markdown links / bare URLs from the allow-list; others removed (link text kept)."""
    allowed_norm: set[str] = set()
    for link in allowed:
        allowed_norm.update({link, link.rstrip("/") or "/"})

    def norm(url: str) -> str:
        url = url.strip()
        return lead_form_path if url in LEAD_FORM_ALIASES else url

    def is_allowed(url: str) -> bool:
        url = norm(url)
        base = url.split("#", 1)[0]
        candidates = {url, url.rstrip("/") or "/", base, base.rstrip("/") or "/"}
        return any(c and c in allowed_norm for c in candidates)

    kept: list[str] = []

    def md_link(match: re.Match[str]) -> str:
        label, url = match.group(1), match.group(2)
        if url and is_allowed(url):
            kept.append(f"[{label}]({norm(url)})")
            return f"{_KEEP_OPEN}{len(kept) - 1}{_KEEP_CLOSE}"
        return label

    def bare_url(match: re.Match[str]) -> str:
        url = match.group(2)
        trail = ""
        while url and url[-1] in _TRAILING_PUNCT:
            trail = url[-1] + trail
            url = url[:-1]
        return match.group(0) if is_allowed(url) else trail

    out = _MD_LINK.sub(md_link, reply)
    out = _BARE_URL.sub(bare_url, out)
    out = re.sub(
        re.escape(_KEEP_OPEN) + r"(\d+)" + re.escape(_KEEP_CLOSE),
        lambda m: kept[int(m.group(1))],
        out,
    )
    return re.sub(r"[ \t]{2,}", " ", out).strip()


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Assistant:
    """Чат-ассистент по базе знаний сайта; зависимости внедряются (тесты подменяют LLM и часы)."""

    def __init__(
        self,
        kb: KnowledgeBase,
        templates: Templates,
        sessions: SessionStore,
        registry: MissRegistry,
        miss_log: MissLog,
        classify_client: ChatModel,
        answer_client: ChatModel,
        settings: Settings | ChatConfig,
        *,
        lead_form_path: str = "/lead.html",
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self.kb = kb
        self.templates = templates
        self.sessions = sessions
        self.registry = registry
        self.miss_log = miss_log
        self.classify_client = classify_client
        self.answer_client = answer_client
        if isinstance(settings, Settings):
            self._cfg = settings.profile.chat
            self._lead_form_path = settings.profile.kb.lead_form_path
        else:
            self._cfg = settings
            self._lead_form_path = lead_form_path
        self._clock = clock
        self._vocab = frozenset(kb.vocabulary())
        self._classify_vars = {
            "vocabulary": ", ".join(kb.vocabulary()),
            "cases": "\n".join(
                f"- {slug}: {kb.cases[slug].title}" for slug in kb.case_slugs()
            ) or "- none",
        }
        self._site_map_text = templates.render_site_map()

    # ---- public API -------------------------------------------------------------------------

    def handle(self, session_id: str | None, text: str) -> ChatResult:
        """Один ход. Ошибки LLM пробрасываются; на любой исход пишется метаданный `chat_turn`."""
        t0 = time.perf_counter()
        cfg = self._cfg
        sid = self.sessions.ensure(session_id)
        history_cls = self.sessions.get_window(
            sid, cfg.classifier_window_messages, cfg.answer_window_chars
        )
        history_ans = self.sessions.get_window(
            sid, cfg.answer_window_messages, cfg.answer_window_chars
        )
        self.sessions.append(sid, "user", text)
        meta = TurnMeta()
        step = "classify"
        try:
            cls = self._classify(text, history_cls, meta)
            if cls.intent == "off_topic":
                reply = (
                    self.templates.provocation
                    if cls.off_topic_reason == "provocation"
                    else self.templates.off_topic
                )
                result = ChatResult(reply=reply, intent="off_topic", kind=None, action=None,
                                    session_id=sid, tags=list(cls.tags), meta=meta)
            elif cls.intent == "own_project":
                result = ChatResult(reply=self.templates.own_project, intent="own_project",
                                    kind=None, action="estimator", session_id=sid,
                                    tags=list(cls.tags), meta=meta)
            else:
                step = "answer"
                result = self._site_kb(sid, text, history_ans, cls, meta)
            self.sessions.append(sid, "assistant", result.reply)
            self._log_turn(result, int((time.perf_counter() - t0) * 1000), outcome="success")
            return result
        except Exception as exc:
            self._log_turn_failure(
                meta,
                int((time.perf_counter() - t0) * 1000),
                failed_step=step,
                exc=exc,
            )
            raise

    def mark_form_sent(self, miss_id: str, session_id: str) -> bool:
        """Отметка `form_sent` (идемпотентно); False — нет промаха / истёк / чужая сессия."""
        outcome = self.registry.mark(miss_id, session_id)
        if outcome == "not_found":
            return False
        if outcome == "new":
            self.miss_log.write_form_sent(miss_id)
        return True

    # ---- steps --------------------------------------------------------------------------------

    @staticmethod
    def _account(meta: TurnMeta, step: str, resp: LlmResponse) -> None:
        meta.models[step] = resp.model
        meta.prompts[step] = resp.prompt_version
        meta.tokens[f"{step}_in"] += resp.prompt_tokens or 0
        meta.tokens[f"{step}_out"] += resp.completion_tokens or 0

    def _call_json(
        self,
        client: ChatModel,
        step: str,
        model: type[M],
        messages: list[dict[str, str]],
        prompt_vars: Mapping[str, str],
        meta: TurnMeta,
    ) -> M | None:
        """Один вызов + не более одного repair; `None`, если всё ещё невалидно."""
        return call_json_with_repair(
            client,
            model,
            messages,
            prompt_vars,
            on_response=lambda resp: self._account(meta, step, resp),
        )

    def _classify(self, text: str, history: list[Message], meta: TurnMeta) -> ClassifyOut:
        messages = [{"role": "user", "content": build_user_block(history, text)}]
        out = self._call_json(self.classify_client, "classify", ClassifyOut, messages,
                              self._classify_vars, meta)
        if out is None:
            meta.classify_fallback = True
            return ClassifyOut(intent="site_kb", kind="faq", tags=[], case=None)
        tags = [t for t in dict.fromkeys(out.tags) if t in self._vocab]
        case = out.case if out.case in self.kb.cases else None
        return out.model_copy(update={"tags": tags, "case": case})

    def _site_kb(
        self,
        sid: str,
        text: str,
        history: list[Message],
        cls: ClassifyOut,
        meta: TurnMeta,
    ) -> ChatResult:
        retrieval = self.kb.retrieve(text, cls.tags, cls.case, cls.kind)
        meta.retrieved_n = len(retrieval.ids)
        if retrieval.empty:
            meta.answered = False
            return self._miss(sid, text, cls, None, meta)
        answer = self._answer(text, history, retrieval, meta)
        valid_ids = [i for i in dict.fromkeys(answer.used_ids) if i in retrieval.ids]
        if answer.answered and valid_ids:
            meta.answered = True
            reply = filter_reply_links(answer.reply, retrieval.links, self._lead_form_path)
            return ChatResult(reply=reply, intent="site_kb", kind=cls.kind, action=None,
                              session_id=sid, used_ids=valid_ids, tags=list(cls.tags),
                              case=cls.case, meta=meta)
        meta.answered = False
        miss_tag = None if answer.answered else answer.miss_tag
        return self._miss(sid, text, cls, miss_tag, meta)

    def _answer(
        self, text: str, history: list[Message], retrieval: Retrieval, meta: TurnMeta
    ) -> AnswerOut:
        messages = [{"role": "user", "content": build_user_block(history, text)}]
        prompt_vars = {"kb_context": retrieval.context_text, "site_map": self._site_map_text}
        out = self._call_json(self.answer_client, "answer", AnswerOut, messages, prompt_vars,
                              meta)
        if out is None:
            raise LlmResponseInvalid("answer output invalid after repair")
        return out

    def _miss(
        self,
        sid: str,
        text: str,
        cls: ClassifyOut,
        miss_tag: str | None,
        meta: TurnMeta,
    ) -> ChatResult:
        if miss_tag == "tech_detail":
            reply = self._tech_detail_reply(cls.case)
        else:
            reply = self.templates.kb_miss
        miss_id = new_miss_id()
        self.miss_log.write_miss(
            miss_id=miss_id,
            question=text,
            intent=cls.intent,
            kind=cls.kind,
            tags=list(cls.tags),
            case=cls.case,
            miss_tag=miss_tag,
            models=meta.models,
            prompts=meta.prompts,
            tokens=meta.tokens,
        )
        self.registry.register(miss_id, sid)
        return ChatResult(reply=reply, intent="site_kb", kind=cls.kind, action="feedback_form",
                          session_id=sid, miss_id=miss_id, tags=list(cls.tags), case=cls.case,
                          meta=meta)

    def _tech_detail_reply(self, case: str | None) -> str:
        parts = [self.templates.tech_detail_miss]
        info = self.kb.cases.get(case) if case else None
        if info is not None and info.tech_public:
            links = "\n".join(f"- [{url}]({url})" for url in info.tech_public)
            parts.append(f"{self.templates.tech_public_intro}\n{links}")
        if info is not None and info.nda:
            parts.append(self.templates.nda_note)
        return "\n\n".join(parts)

    def _log_turn(
        self, result: ChatResult, duration_ms: int, *, outcome: str = "success"
    ) -> None:
        meta = result.meta
        record: dict[str, object] = {
            "ts": self._clock().isoformat(timespec="seconds"),
            "event": "chat_turn",
            "outcome": outcome,
            "intent": result.intent,
            "kind": result.kind,
            "action": result.action,
            "tags_n": len(result.tags),
            "retrieved_n": meta.retrieved_n,
            "answered": meta.answered,
            "classify_fallback": meta.classify_fallback,
            "models": meta.models,
            "prompts": meta.prompts,
            "tokens": meta.tokens,
            "duration_ms": duration_ms,
        }
        if self._cfg.log_session_id:
            record["session_id"] = result.session_id
        log.info("chat_turn %s", json.dumps(record, ensure_ascii=False))

    def _log_turn_failure(
        self,
        meta: TurnMeta,
        duration_ms: int,
        *,
        failed_step: str,
        exc: BaseException,
    ) -> None:
        """Метаданные неуспешного хода: код/шаг/длительность; без текста, session_id, IP."""
        if isinstance(exc, LlmError):
            error_code = exc.code
        else:
            error_code = "internal"
        record: dict[str, object] = {
            "ts": self._clock().isoformat(timespec="seconds"),
            "event": "chat_turn",
            "outcome": "failure",
            "failed_step": failed_step,
            "error_code": error_code,
            "err_type": type(exc).__name__,
            "classify_fallback": meta.classify_fallback,
            "models": meta.models,
            "prompts": meta.prompts,
            "tokens": meta.tokens,
            "retrieved_n": meta.retrieved_n,
            "duration_ms": duration_ms,
        }
        log.info("chat_turn %s", json.dumps(record, ensure_ascii=False))
