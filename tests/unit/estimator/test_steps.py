"""[S2a-STEP] LLM step validation, repair, votes, drop unknown values."""

from __future__ import annotations

import json
from typing import Any

import pytest

from estimator.config import EstimatorConfig
from estimator.schemas import ProfileLlmOut
from estimator.steps import (
    StepError,
    normalize_profile_facts,
    run_blocks_step,
    run_items_step,
    run_profile_step,
)
from llm.client import LlmResponse, LlmUnavailable
from tests.unit.estimator.canned_llm import base_profile, item


class ScriptedModel:
    def __init__(self, texts: list[str] | list[dict[str, Any]]) -> None:
        self._texts = [
            t if isinstance(t, str) else json.dumps(t, ensure_ascii=False) for t in texts
        ]
        self.calls = 0

    def chat_messages(self, messages, *, json_mode=None, prompt_vars=None):  # noqa: ANN001
        _ = (messages, json_mode, prompt_vars)
        if self.calls >= len(self._texts):
            raise LlmUnavailable("exhausted")
        text = self._texts[self.calls]
        self.calls += 1
        if text == "__fail__":
            raise LlmUnavailable("boom")
        return LlmResponse(
            text=text,
            model="scripted",
            provider="scripted",
            prompt_version="v1",
            prompt_tokens=1,
            completion_tokens=1,
            total_tokens=2,
            latency_ms=1,
        )


def test_unknown_vocab_dropped(estimator_cfg: EstimatorConfig) -> None:
    raw = ProfileLlmOut.model_validate(
        {
            **base_profile(),
            "ai_scope": {"value": "not_a_scope", "confidence": "stated", "evidence": "x"},
            "pd_signals": {
                "value": ["healthcare", "alien_signal"],
                "confidence": "stated",
                "evidence": "x",
            },
        }
    )
    facts, dropped = normalize_profile_facts(raw, estimator_cfg)
    assert facts.ai_scope.value is None
    assert facts.pd_signals.value == ["healthcare"]
    assert dropped >= 2


def test_unknown_block_and_item_dropped(estimator_cfg: EstimatorConfig) -> None:
    blocks_model = ScriptedModel(
        [
            {
                "blocks": [
                    {"kind": "ghost", "purpose_ru": "x"},
                    {"kind": "input_channel", "purpose_ru": "in"},
                ]
            }
        ]
    )
    blocks, meta = run_blocks_step(
        "tz", derived={}, client=blocks_model, cfg=estimator_cfg
    )
    assert [b["kind"] for b in blocks] == ["input_channel"]
    assert meta.dropped_values >= 1

    items_model = ScriptedModel(
        [
            {
                "items": [
                    item("not_a_key"),
                    item(
                        "telegram_bot",
                        reasons=["not_allowed_reason", "fuzzy_rules"],
                    ),
                    item(
                        "telegram_bot",
                        hours=99,
                        price_rub=1000,
                    ),  # extras must never reach WorkItem/scoring
                ]
            }
        ]
    )
    items, imeta = run_items_step(
        "tz",
        block={"kind": "input_channel", "purpose_ru": "t"},
        derived={},
        client=items_model,
        cfg=estimator_cfg,
    )
    assert all(i.key == "telegram_bot" for i in items)
    assert all("hours" not in i.model_dump() for i in items)
    assert imeta.dropped_values >= 1


def test_one_repair_then_ok(estimator_cfg: EstimatorConfig) -> None:
    model = ScriptedModel(["not-json", base_profile()])
    facts, meta = run_profile_step("tz", client=model, cfg=estimator_cfg, votes=1)
    assert facts.ai_scope.value == "ai_core"
    assert meta.repair_used is True
    assert model.calls == 2


def test_repair_exhausted_raises(estimator_cfg: EstimatorConfig) -> None:
    model = ScriptedModel(["bad1", "bad2"])
    with pytest.raises(StepError) as exc:
        run_profile_step("tz", client=model, cfg=estimator_cfg, votes=1)
    assert exc.value.code == "provider_unavailable"


def test_votes_three_majority(estimator_cfg: EstimatorConfig) -> None:
    p1 = base_profile(
        task_types={
            "primary": "faq_bot",
            "secondary": [],
            "confidence": "stated",
            "evidence": "a",
        }
    )
    p2 = base_profile(
        task_types={
            "primary": "faq_bot",
            "secondary": [],
            "confidence": "stated",
            "evidence": "b",
        }
    )
    p3 = base_profile(
        task_types={
            "primary": "voice_bot",
            "secondary": [],
            "confidence": "stated",
            "evidence": "c",
        }
    )
    model = ScriptedModel([p1, p2, p3])
    facts, _ = run_profile_step("tz", client=model, cfg=estimator_cfg, votes=3)
    assert facts.task_types.primary == "faq_bot"
    assert model.calls == 3


def test_extra_hours_fields_ignored_at_parse() -> None:
    raw = {
        "items": [
            {
                "key": "telegram_bot",
                "volume": None,
                "volume_source": "assumed",
                "reasons": [],
                "evidence": "x",
                "hours": 999,
                "price": 50000,
            }
        ]
    }
    # ItemsLlmOut ignores extras; WorkItem forbids them
    from estimator.schemas import ItemsLlmOut, WorkItem

    parsed = ItemsLlmOut.model_validate(raw)
    # Top-level ItemsLlmOut ignores unknown keys on the wrapper; item dicts are
    # plain dicts — run_items_step only copies allow-listed fields into WorkItem.
    assert parsed.items[0]["key"] == "telegram_bot"
    wi = WorkItem(
        block_kind="input_channel",
        key="telegram_bot",
        volume=None,
        volume_source="assumed",
        reasons=[],
        evidence="x",
    )
    dumped = wi.model_dump()
    assert "hours" not in dumped
    assert "price" not in dumped
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        WorkItem.model_validate(
            {
                "block_kind": "input_channel",
                "key": "telegram_bot",
                "hours": 999,
                "price": 1,
            }
        )
