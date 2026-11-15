"""Deterministic fake ChatModel for offline smoke (dev-only, never default)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from estimator.config import EstimatorConfig
from estimator.steps import LlmFactory
from llm.client import LlmResponse


class FakeChatModel:
    def __init__(self, task_name: str, cfg: EstimatorConfig) -> None:
        self.task_name = task_name
        self.cfg = cfg

    def chat_messages(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool | None = None,
        prompt_vars: Mapping[str, str] | None = None,
    ) -> LlmResponse:
        _ = (messages, json_mode, prompt_vars)
        text = json.dumps(self._payload(), ensure_ascii=False)
        return LlmResponse(
            text=text,
            model="fake",
            provider="fake",
            prompt_version="fake_v1",
            prompt_tokens=10,
            completion_tokens=20,
            total_tokens=30,
            latency_ms=1,
        )

    def _payload(self) -> dict[str, Any]:
        if self.task_name in ("estimate_profile", "estimate_prelabel"):
            return {
                "ai_scope": {
                    "value": "ai_core",
                    "confidence": "stated",
                    "evidence": "fake",
                },
                "modality": {
                    "value": "text",
                    "confidence": "stated",
                    "evidence": "fake",
                },
                "mode": {
                    "value": "dialog",
                    "confidence": "stated",
                    "evidence": "fake",
                },
                "project_type": {
                    "value": "chat_bot",
                    "confidence": "stated",
                    "evidence": "fake",
                },
                "channels": {
                    "value": ["telegram"],
                    "confidence": "stated",
                    "evidence": "fake",
                },
                "type_tags": {
                    "value": {"knowledge": "faq", "scenario": "free_qa"},
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "task_types": {
                    "primary": "faq_bot",
                    "secondary": ["qa_over_docs"],
                    "confidence": "stated",
                    "evidence": "fake",
                },
                "functions_count": {
                    "value": "1",
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "rules_clarity": {
                    "value": "clear",
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "custom_training": {
                    "value": "none",
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "corpus_size": {
                    "value": "small",
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "corpus_updates": {
                    "value": "static",
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "data_formats": {
                    "value": ["web_pages"],
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "labeled_data": {
                    "value": "no",
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "pd_signals": {
                    "value": [],
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "load_signals": {
                    "value": ["single_user"],
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "deploy_explicit": {
                    "value": "cloud_ok",
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "interface": {
                    "value": "messenger_bot",
                    "confidence": "stated",
                    "evidence": "fake",
                },
                "rich_ui_signals": {"value": [], "confidence": "inferred", "evidence": "fake"},
                "accuracy_signals": {"value": [], "confidence": "inferred", "evidence": "fake"},
                "latency_signals": {
                    "value": ["site_chat"],
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "integrations": {
                    "value": ["messengers"],
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "client_tech": {"value": [], "confidence": "unknown", "evidence": None},
                "client_language": {
                    "value": "python",
                    "required": False,
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "content_languages": {
                    "value": "ru",
                    "confidence": "inferred",
                    "evidence": "fake",
                },
                "out_of_scope_reason": {
                    "value": None,
                    "confidence": "unknown",
                    "evidence": None,
                },
                "simpler_possible": {
                    "value": None,
                    "confidence": "unknown",
                    "evidence": None,
                },
                "users_per_day": {"value": None, "confidence": "unknown", "evidence": None},
                "requests_per_day": {
                    "value": None,
                    "confidence": "unknown",
                    "evidence": None,
                },
                "fps_required": {"value": None, "confidence": "unknown", "evidence": None},
            }
        if self.task_name == "estimate_kp_slots":
            return {
                "title_subject": "чат-бота для FAQ",
                "inputs": ["сообщения пользователя в Telegram"],
                "outputs": ["ответы по базе знаний", "эскалация к человеку при необходимости"],
                "proposals": [
                    {"topic": "Канал", "proposal": "Telegram"},
                    {"topic": "Память", "proposal": "в рамках сессии"},
                ],
            }
        if self.task_name == "estimate_kp_judge":
            return {
                "clarity": 4,
                "correspondence": 4,
                "missing_items": 1,
                "comments": ["стек и этапы читаемы", "уточнить объём базы знаний"],
            }
        if self.task_name == "estimate_blocks":
            return {
                "blocks": [
                    {"kind": "input_channel", "purpose_ru": "вход"},
                    {"kind": "understanding", "purpose_ru": "понимание"},
                    {"kind": "knowledge", "purpose_ru": "база"},
                    {"kind": "agent_logic", "purpose_ru": "логика"},
                    {"kind": "output_channel", "purpose_ru": "ответ"},
                ]
            }
        if self.task_name == "estimate_items":
            # minimal valid items; keys must exist in catalog
            return {
                "items": [
                    {
                        "key": "telegram_bot",
                        "volume": None,
                        "volume_source": "assumed",
                        "reasons": [],
                        "evidence": "fake",
                    },
                    {
                        "key": "classify_binary",
                        "volume": {"n_classes": [2, 2]},
                        "volume_source": "assumed",
                        "reasons": [],
                        "evidence": "fake",
                    },
                    {
                        "key": "small",
                        "volume": None,
                        "volume_source": "assumed",
                        "reasons": [],
                        "evidence": "fake",
                    },
                    {
                        "key": "linear",
                        "volume": None,
                        "volume_source": "assumed",
                        "reasons": [],
                        "evidence": "fake",
                    },
                    {
                        "key": "text_reply",
                        "volume": None,
                        "volume_source": "assumed",
                        "reasons": [],
                        "evidence": "fake",
                    },
                ]
            }
        return {}


def make_fake_factory(cfg: EstimatorConfig) -> LlmFactory:
    def factory(task_name: str) -> FakeChatModel:
        return FakeChatModel(task_name, cfg)

    return factory
