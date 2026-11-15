"""KpDocument schema + length-cap validators (kp_document.md)."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

KpMode = Literal["standard", "complex_conditions"]
StageKey = Literal["mvp", "demo", "handover"]

_SENTENCE_SPLIT = re.compile(r"[.!?…]+")


def _sentence_count(text: str) -> int:
    parts = [p.strip() for p in _SENTENCE_SPLIT.split(text) if p.strip()]
    return max(1, len(parts)) if text.strip() else 0


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class KpProposal(_Strict):
    topic: str = Field(max_length=120)
    proposal: str = Field(max_length=160)


class KpVariant(_Strict):
    id: str = Field(max_length=40)
    summary: str = Field(max_length=200)
    note: str = Field(default="", max_length=200)
    preferred: bool = False


class KpStackRow(_Strict):
    layer: str = Field(max_length=80)
    choice: str = Field(max_length=160)
    choice_alt: str | None = Field(default=None, max_length=160)


class KpStage(_Strict):
    key: StageKey
    deliverable: str = Field(max_length=160)


class KpRisk(_Strict):
    key: str = Field(max_length=64)
    title: str = Field(max_length=160)
    evidence: str = Field(max_length=400)
    action: str = Field(max_length=400)

    @field_validator("evidence", "action")
    @classmethod
    def _max_sentences(cls, v: str) -> str:
        if _sentence_count(v) > 3:
            raise ValueError("risk text must be ≤ 3 sentences")
        return v


class KpContacts(_Strict):
    brand: str
    year: int
    email: str
    telegram: str
    telegram_label: str


class KpDocument(_Strict):
    schema_version: Literal[1] = 1
    mode: KpMode
    title_subject: str = Field(max_length=160)
    inputs: list[str] = Field(min_length=1)
    outputs: list[str] = Field(min_length=1)
    proposals: list[KpProposal] = Field(default_factory=list)
    variants: list[KpVariant] = Field(default_factory=list)
    work_order: list[str] = Field(default_factory=list)
    extra_checks: list[str] = Field(default_factory=list)
    stack: list[KpStackRow] = Field(min_length=1)
    stages: list[KpStage] = Field(min_length=3, max_length=3)
    term_ru: str
    price_ru: str
    price_is_orient_only: bool
    optional_after_mvp: list[str] = Field(default_factory=list)
    runtime_excluded: list[str] = Field(default_factory=list)
    risks: list[KpRisk] = Field(default_factory=list)
    arch_questions: list[str] = Field(default_factory=list, max_length=6)
    materials: list[str] = Field(default_factory=list)
    contacts: KpContacts

    @field_validator("inputs", "outputs")
    @classmethod
    def _item_120(cls, items: list[str]) -> list[str]:
        for it in items:
            if len(it) > 120:
                raise ValueError("input/output item must be ≤ 120 chars")
        return items

    @field_validator("work_order", "extra_checks")
    @classmethod
    def _item_200(cls, items: list[str]) -> list[str]:
        for it in items:
            if len(it) > 200:
                raise ValueError("work_order/extra_checks item must be ≤ 200 chars")
        return items

    @field_validator("arch_questions")
    @classmethod
    def _q_caps(cls, items: list[str]) -> list[str]:
        if len(items) > 6:
            raise ValueError("arch_questions max 6")
        for it in items:
            if len(it) > 400:
                raise ValueError("arch_question must be ≤ 400 chars")
            if _sentence_count(it) > 3:
                raise ValueError("arch_question must be ≤ 3 sentences")
        return items

    @model_validator(mode="after")
    def _stages_keys(self) -> KpDocument:
        keys = [s.key for s in self.stages]
        if keys != ["mvp", "demo", "handover"]:
            raise ValueError("stages must be mvp, demo, handover in order")
        if self.price_is_orient_only != (self.mode == "complex_conditions"):
            raise ValueError("price_is_orient_only must match complex_conditions mode")
        return self
