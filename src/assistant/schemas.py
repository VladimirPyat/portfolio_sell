"""Схемы ответа классификатора / отвечающей модели и результат хода (assistant.md)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

Intent = Literal["off_topic", "site_kb", "own_project"]
Kind = Literal["faq", "objection"]
Action = Literal["feedback_form", "estimator"]

_NULLS = {"", "null", "none", "—", "-"}


def _nullish(value: Any) -> Any:
    if isinstance(value, str) and value.strip().lower() in _NULLS:
        return None
    return value


class ClassifyOut(BaseModel):
    """`{intent, kind, tags[], case, off_topic_reason}`; строковое "null"/"none" → None."""

    model_config = ConfigDict(extra="ignore")

    intent: Intent
    kind: Kind | None = None
    tags: list[str] = []
    case: str | None = None
    off_topic_reason: Literal["unrelated", "provocation"] | None = None

    @field_validator("kind", "case", "off_topic_reason", mode="before")
    @classmethod
    def _null_strings(cls, value: Any) -> Any:
        return _nullish(value)

    @field_validator("tags", mode="before")
    @classmethod
    def _tags_list(cls, value: Any) -> Any:
        return [] if value is None else value

    @model_validator(mode="after")
    def _kind_only_for_site_kb(self) -> ClassifyOut:
        if self.intent == "site_kb":
            if self.kind is None:
                self.kind = "faq"
        else:
            self.kind = None
        if self.intent != "off_topic":
            self.off_topic_reason = None
        return self


class AnswerOut(BaseModel):
    """`{answered, reply, used_ids[], miss_tag}`; answered=true требует непустой reply."""

    model_config = ConfigDict(extra="ignore")

    answered: bool
    reply: str = ""
    used_ids: list[str] = []
    miss_tag: Literal["tech_detail"] | None = None

    @field_validator("miss_tag", mode="before")
    @classmethod
    def _null_strings(cls, value: Any) -> Any:
        return _nullish(value)

    @field_validator("reply", mode="before")
    @classmethod
    def _reply_str(cls, value: Any) -> Any:
        return "" if value is None else value

    @field_validator("used_ids", mode="before")
    @classmethod
    def _ids_list(cls, value: Any) -> Any:
        return [] if value is None else value

    @model_validator(mode="after")
    def _reply_when_answered(self) -> AnswerOut:
        if self.answered and not self.reply.strip():
            raise ValueError("answered=true requires a non-empty reply")
        return self


@dataclass
class TurnMeta:
    """Метаданные хода для лога `chat_turn` и записи промаха (без текста)."""

    classify_fallback: bool = False
    retrieved_n: int = 0
    answered: bool | None = None
    models: dict[str, str | None] = field(
        default_factory=lambda: {"classify": None, "answer": None}
    )
    prompts: dict[str, str | None] = field(
        default_factory=lambda: {"classify": None, "answer": None}
    )
    tokens: dict[str, int] = field(
        default_factory=lambda: {
            "classify_in": 0,
            "classify_out": 0,
            "answer_in": 0,
            "answer_out": 0,
        }
    )


@dataclass
class ChatResult:
    """Результат `Assistant.handle`; `used_ids`, `tags`, `meta` — внутренние (не в HTTP-ответе)."""

    reply: str
    intent: Intent
    kind: Kind | None
    action: Action | None
    session_id: str
    miss_id: str | None = None
    used_ids: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    case: str | None = None
    meta: TurnMeta = field(default_factory=TurnMeta)
