"""Scenario canned LLM factory for offline estimator tests (synthetic only)."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping
from typing import Any

from estimator.config import EstimatorConfig
from llm.client import LlmResponse, LlmUnavailable

FactDict = dict[str, Any]


def _f(value: Any, confidence: str = "stated", evidence: str = "synthetic") -> FactDict:
    return {"value": value, "confidence": confidence, "evidence": evidence}


def base_profile(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "ai_scope": _f("ai_core"),
        "task_types": {
            "primary": "faq_bot",
            "secondary": [],
            "confidence": "stated",
            "evidence": "synthetic",
        },
        "functions_count": _f("1", "inferred"),
        "rules_clarity": _f("clear", "inferred"),
        "custom_training": _f("none", "inferred"),
        "corpus_size": _f("small", "inferred"),
        "corpus_updates": _f("static", "inferred"),
        "data_formats": _f(["web_pages"], "inferred"),
        "labeled_data": _f("no", "inferred"),
        "pd_signals": _f([], "inferred"),
        "load_signals": _f(["single_user"], "inferred"),
        "deploy_explicit": _f("cloud_ok", "inferred"),
        "interface": _f("messenger_bot"),
        "rich_ui_signals": _f([], "inferred"),
        "accuracy_signals": _f([], "inferred"),
        "latency_signals": _f(["site_chat"], "inferred"),
        "integrations": _f(["messengers"], "inferred"),
        "client_tech": _f([], "unknown", None),
        "client_language": {
            "value": "python",
            "required": False,
            "confidence": "inferred",
            "evidence": "synthetic",
        },
        "content_languages": _f("ru", "inferred"),
        "out_of_scope_reason": _f(None, "unknown", None),
        "simpler_possible": _f(None, "unknown", None),
        "users_per_day": _f(None, "unknown", None),
        "requests_per_day": _f(None, "unknown", None),
        "fps_required": _f(None, "unknown", None),
    }
    data.update(overrides)
    return data


def item(
    key: str,
    *,
    volume: dict[str, list[int]] | None = None,
    reasons: list[str] | None = None,
    evidence: str = "synthetic",
    **extra: Any,
) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "key": key,
        "volume": volume,
        "volume_source": "assumed" if volume else "assumed",
        "reasons": reasons or [],
        "evidence": evidence,
    }
    raw.update(extra)
    return raw


SCENARIOS: dict[str, dict[str, Any]] = {
    "f1": {
        "profile": base_profile(
            task_types={
                "primary": "text_classification",
                "secondary": [],
                "confidence": "stated",
                "evidence": "sentiment",
            },
            corpus_size=_f("tiny", "inferred"),
            labeled_data=_f("yes", "inferred"),
            interface=_f("none_api_batch"),
            latency_signals=_f(["overnight_ok"], "inferred"),
            integrations=_f(["custom_api"], "inferred"),
            load_signals=_f(["single_user"], "inferred"),
            requests_per_day=_f(80, "stated"),
        ),
        "blocks": [
            {"kind": "input_channel", "purpose_ru": "HTTP вход"},
            {"kind": "understanding", "purpose_ru": "бинарная классификация"},
            {"kind": "output_channel", "purpose_ru": "ответ"},
        ],
        "items": {
            "input_channel": [item("http_webhook")],
            "understanding": [item("classify_binary")],
            "output_channel": [item("text_reply")],
        },
    },
    "f2": {
        "profile": base_profile(
            task_types={
                "primary": "qa_over_docs",
                "secondary": [],
                "confidence": "stated",
                "evidence": "rag",
            },
            corpus_size=_f("tiny"),
            data_formats=_f(["pdf"], "stated"),
            client_tech=_f(
                [{"name": "Qdrant RAG", "kind": "pattern"}],
                "stated",
                "нужен RAG",
            ),
            interface=_f("messenger_bot"),
        ),
        "blocks": [
            {"kind": "input_channel", "purpose_ru": "telegram"},
            {"kind": "knowledge", "purpose_ru": "пять файлов"},
            {"kind": "agent_logic", "purpose_ru": "QA"},
            {"kind": "output_channel", "purpose_ru": "ответ"},
        ],
        "items": {
            "input_channel": [item("telegram_bot")],
            "knowledge": [item("tiny")],
            "agent_logic": [item("linear")],
            "output_channel": [item("text_reply")],
        },
    },
    "f3": {
        "profile": base_profile(
            task_types={
                "primary": "action_agent",
                "secondary": [],
                "confidence": "stated",
                "evidence": "clinic",
            },
            pd_signals=_f(["healthcare"], "stated"),
            deploy_explicit=_f("on_prem_required", "stated"),
            interface=_f("messenger_bot"),
            integrations=_f(["messengers"], "stated"),
        ),
        "blocks": [
            {"kind": "input_channel", "purpose_ru": "telegram"},
            {"kind": "agent_logic", "purpose_ru": "запись"},
            {"kind": "integrations", "purpose_ru": "расписание"},
            {"kind": "output_channel", "purpose_ru": "подтверждение"},
        ],
        "items": {
            "input_channel": [item("telegram_bot")],
            "agent_logic": [item("branching")],
            "integrations": [item("google_calendar")],
            "output_channel": [item("text_reply")],
        },
    },
    "f4": {
        "profile": base_profile(
            task_types={
                "primary": "face_identification",
                "secondary": [],
                "confidence": "stated",
                "evidence": "face",
            },
            pd_signals=_f(["biometrics", "hr_employees"], "stated"),
            accuracy_signals=_f(["identification", "security_access"], "stated"),
            deploy_explicit=_f("on_prem_required", "stated"),
            interface=_f("none_api_batch"),
            latency_signals=_f(["overnight_ok"], "inferred"),
            load_signals=_f(["internal_team"], "inferred"),
        ),
        "blocks": [
            {"kind": "input_channel", "purpose_ru": "камеры"},
            {"kind": "understanding", "purpose_ru": "лица"},
            {"kind": "agent_logic", "purpose_ru": "решение"},
            {"kind": "output_channel", "purpose_ru": "доступ"},
        ],
        "items": {
            "input_channel": [item("http_webhook")],
            "understanding": [item("vision")],
            "agent_logic": [item("linear")],
            "output_channel": [item("text_reply")],
        },
    },
    "f5": {
        "profile": base_profile(
            task_types={
                "primary": "call_analytics",
                "secondary": [],
                "confidence": "stated",
                "evidence": "calls",
            },
            load_signals=_f(["chain_branches", "all_calls"], "stated"),
            pd_signals=_f(["call_records"], "stated"),
            deploy_explicit=_f("on_prem_required", "stated"),
            data_formats=_f(["audio"], "stated"),
            latency_signals=_f(["overnight_ok"], "inferred"),
            interface=_f("simple_web"),
        ),
        "blocks": [
            {"kind": "input_channel", "purpose_ru": "телефония"},
            {"kind": "understanding", "purpose_ru": "STT"},
            {"kind": "agent_logic", "purpose_ru": "аналитика"},
            {"kind": "output_channel", "purpose_ru": "отчёт"},
            {"kind": "ui", "purpose_ru": "кабинет"},
        ],
        "items": {
            "input_channel": [item("voice_sip")],
            "understanding": [item("stt_diarization")],
            "agent_logic": [item("branching")],
            "output_channel": [item("document_pdf_excel")],
            "ui": [item("simple_admin")],
        },
    },
    "f6": {
        "profile": base_profile(
            task_types={
                "primary": "voice_bot",
                "secondary": [],
                "confidence": "stated",
                "evidence": "voice",
            },
            corpus_size=_f("tiny"),
            latency_signals=_f(["voice_dialog"], "stated"),
            rules_clarity=_f("clear"),
            functions_count=_f("1"),
            interface=_f("none_api_batch"),
            integrations=_f(["telephony"], "stated"),
        ),
        "blocks": [
            {"kind": "input_channel", "purpose_ru": "SIP"},
            {"kind": "understanding", "purpose_ru": "STT"},
            {"kind": "agent_logic", "purpose_ru": "линейная логика"},
            {"kind": "knowledge", "purpose_ru": "FAQ"},
            {"kind": "output_channel", "purpose_ru": "TTS"},
        ],
        "items": {
            "input_channel": [item("voice_sip")],
            "understanding": [item("stt_basic")],
            "agent_logic": [item("linear")],
            "knowledge": [item("tiny")],
            "output_channel": [item("tts_voice")],
        },
    },
    "f7": {
        "profile": base_profile(
            task_types={
                "primary": "multi_step_agent",
                "secondary": [],
                "confidence": "stated",
                "evidence": "agents",
            },
            accuracy_signals=_f(["document_checks"], "stated"),
            rules_clarity=_f("fuzzy"),
            functions_count=_f("4_plus"),
            interface=_f("messenger_bot"),
            integrations=_f(["messengers", "amocrm"], "stated"),
            latency_signals=_f(["site_chat"], "inferred"),
        ),
        "blocks": [
            {"kind": "input_channel", "purpose_ru": "Telegram"},
            {"kind": "agent_logic", "purpose_ru": "3 агента"},
            {"kind": "integrations", "purpose_ru": "amoCRM"},
        ],
        "items": {
            "input_channel": [item("telegram_bot")],
            "agent_logic": [
                item(
                    "multi_agent",
                    volume={"n_agents": [3, 3]},
                    reasons=["many_edge_cases"],
                )
            ],
            "integrations": [item("amocrm")],
        },
    },
    "f8": {
        "profile": base_profile(
            ai_scope=_f("no_ai"),
            task_types={
                "primary": None,
                "secondary": [],
                "confidence": "stated",
                "evidence": "wordpress",
            },
        ),
        "blocks": [],
        "items": {},
    },
    "f9": {
        "profile": base_profile(
            ai_scope=_f("out_of_scope"),
            out_of_scope_reason=_f("stack_not_supported"),
            client_language={
                "value": "cpp",
                "required": True,
                "confidence": "stated",
                "evidence": "строго на C++",
            },
        ),
        "blocks": [],
        "items": {},
    },
    "f9b": {
        "profile": base_profile(
            task_types={
                "primary": "faq_bot",
                "secondary": [],
                "confidence": "stated",
                "evidence": "bot",
            },
            client_language={
                "value": "java",
                "required": False,
                "confidence": "stated",
                "evidence": "интеграция по API",
            },
            integrations=_f(["messengers", "custom_api"], "stated"),
        ),
        "blocks": [
            {"kind": "input_channel", "purpose_ru": "telegram"},
            {"kind": "agent_logic", "purpose_ru": "FAQ"},
            {"kind": "integrations", "purpose_ru": "Java API"},
            {"kind": "output_channel", "purpose_ru": "ответ"},
        ],
        "items": {
            "input_channel": [item("telegram_bot")],
            "agent_logic": [item("linear")],
            "integrations": [item("custom_api")],
            "output_channel": [item("text_reply")],
        },
    },
    "f10": {
        "profile": base_profile(
            interface=_f("rich_web_app"),
            rich_ui_signals=_f([], "stated"),
            corpus_size=_f("tiny"),
        ),
        "blocks": [
            {"kind": "input_channel", "purpose_ru": "telegram"},
            {"kind": "knowledge", "purpose_ru": "каталог"},
            {"kind": "agent_logic", "purpose_ru": "FAQ"},
            {"kind": "output_channel", "purpose_ru": "ответ"},
        ],
        "items": {
            "input_channel": [item("telegram_bot")],
            "knowledge": [item("tiny")],
            "agent_logic": [item("linear")],
            "output_channel": [item("text_reply")],
        },
    },
    # --- S2a_v2 composer scenarios (explicit project_type) ---
    "composer_chat": {
        "profile": base_profile(
            project_type=_f("chat_bot", "stated"),
            modality=_f("text", "stated"),
            mode=_f("dialog", "stated"),
            channels=_f(["telegram"], "stated"),
            type_tags=_f(
                {"knowledge": "kb_small", "scenario": "free_qa", "memory": "none"},
                "inferred",
            ),
            task_types={
                "primary": "faq_bot",
                "secondary": [],
                "confidence": "stated",
                "evidence": "composer",
            },
            interface=_f("messenger_bot"),
            integrations=_f(["messengers"], "stated"),
        ),
        "blocks": [],
        "items": {},
    },
    "composer_docs": {
        "profile": base_profile(
            project_type=_f("documents_pipeline", "stated"),
            modality=_f("text", "stated"),
            mode=_f("documents", "stated"),
            type_tags=_f(
                {"source": "upload", "operation": "extract", "input_quality": "clean"},
                "inferred",
            ),
            task_types={
                "primary": "document_extract",
                "secondary": [],
                "confidence": "stated",
                "evidence": "composer",
            },
            interface=_f("none_api_batch"),
            latency_signals=_f(["overnight_ok"], "inferred"),
        ),
        "blocks": [],
        "items": {},
    },
    "composer_image": {
        "profile": base_profile(
            project_type=_f("image_analysis", "stated"),
            modality=_f("vision", "stated"),
            mode=_f("documents", "stated"),
            type_tags=_f(
                {"model_kind": "vlm", "output": "labels"},
                "inferred",
            ),
            task_types={
                "primary": "vision",
                "secondary": [],
                "confidence": "stated",
                "evidence": "composer",
            },
            interface=_f("simple_web"),
            latency_signals=_f(["overnight_ok"], "inferred"),
        ),
        "blocks": [],
        "items": {},
    },
    "composer_faces": {
        "profile": base_profile(
            project_type=_f("video_stream", "stated"),
            modality=_f("vision", "stated"),
            mode=_f("stream", "stated"),
            pd_signals=_f(["biometrics", "hr_employees"], "stated"),
            accuracy_signals=_f(["identification", "security_access"], "stated"),
            deploy_explicit=_f("on_prem_required", "stated"),
            type_tags=_f({"faces": "yes"}, "stated"),
            task_types={
                "primary": "video_analytics",
                "secondary": [],
                "confidence": "stated",
                "evidence": "faces",
            },
            interface=_f("none_api_batch"),
            latency_signals=_f(["overnight_ok"], "inferred"),
        ),
        "blocks": [],
        "items": {},
    },
    "composer_no_ai": {
        "profile": base_profile(
            ai_scope=_f("no_ai"),
            gate_signal=_f("no_ai", "stated"),
            task_types={
                "primary": None,
                "secondary": [],
                "confidence": "stated",
                "evidence": "wordpress",
            },
        ),
        "blocks": [],
        "items": {},
    },
    "composer_stack": {
        "profile": base_profile(
            ai_scope=_f("out_of_scope"),
            out_of_scope_reason=_f("stack_not_supported"),
            gate_signal=_f("stack_not_supported", "stated"),
            client_language={
                "value": "cpp",
                "required": True,
                "confidence": "stated",
                "evidence": "строго на C++",
            },
        ),
        "blocks": [],
        "items": {},
    },
}


class CannedChatModel:
    def __init__(
        self,
        task_name: str,
        scenario: Mapping[str, Any],
        *,
        delay_s: float = 0.0,
        fail: bool = False,
        bad_then_ok: bool = False,
        seen_messages: list[str] | None = None,
        call_log: list[str] | None = None,
    ) -> None:
        self.task_name = task_name
        self.scenario = scenario
        self.delay_s = delay_s
        self.fail = fail
        self.bad_then_ok = bad_then_ok
        self._calls = 0
        self.seen_messages = seen_messages
        self.call_log = call_log

    def chat_messages(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool | None = None,
        prompt_vars: Mapping[str, str] | None = None,
    ) -> LlmResponse:
        _ = (json_mode, prompt_vars)
        if self.call_log is not None:
            self.call_log.append(self.task_name)
        if self.seen_messages is not None:
            for m in messages:
                self.seen_messages.append(m.get("content") or "")
        if self.fail:
            raise LlmUnavailable("forced")
        if self.delay_s:
            time.sleep(self.delay_s)
        self._calls += 1
        if self.bad_then_ok and self._calls == 1:
            return LlmResponse(
                text="not-json",
                model="canned",
                provider="canned",
                prompt_version="canned_v1",
                prompt_tokens=1,
                completion_tokens=1,
                total_tokens=2,
                latency_ms=1,
            )
        return LlmResponse(
            text=json.dumps(self._payload(), ensure_ascii=False),
            model="canned",
            provider="canned",
            prompt_version="canned_v1",
            prompt_tokens=10,
            completion_tokens=20,
            total_tokens=30,
            latency_ms=1,
        )

    def _payload(self) -> dict[str, Any]:
        if self.task_name in ("estimate_profile", "estimate_prelabel"):
            return dict(self.scenario["profile"])
        if self.task_name == "estimate_blocks":
            return {"blocks": list(self.scenario.get("blocks") or [])}
        if self.task_name == "estimate_items":
            # pick items for the block mentioned in last user message / any
            items_map: Mapping[str, list[dict[str, Any]]] = self.scenario.get("items") or {}
            # flatten unique by key order of blocks
            flat: list[dict[str, Any]] = []
            for block in self.scenario.get("blocks") or []:
                flat.extend(items_map.get(block["kind"], []))
            # Prefer block-specific: inspect prompt_vars isn't available; return all keys
            # Steps filter by allowed keys for the block, so returning the union is fine.
            all_items: list[dict[str, Any]] = []
            for lst in items_map.values():
                all_items.extend(lst)
            return {"items": all_items or flat}
        return {}


def make_scenario_factory(
    scenario_id: str,
    cfg: EstimatorConfig,
    *,
    delay_s: float = 0.0,
    fail_task: str | None = None,
    bad_then_ok: bool = False,
    seen_messages: list[str] | None = None,
    call_log: list[str] | None = None,
) -> Callable[[str], CannedChatModel]:
    _ = cfg
    scenario = SCENARIOS[scenario_id]

    def factory(task_name: str) -> CannedChatModel:
        return CannedChatModel(
            task_name,
            scenario,
            delay_s=delay_s if task_name == "estimate_items" else 0.0,
            fail=(fail_task == task_name),
            bad_then_ok=bad_then_ok and task_name == "estimate_profile",
            seen_messages=seen_messages,
            call_log=call_log,
        )

    return factory
