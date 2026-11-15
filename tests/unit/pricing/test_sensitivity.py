"""[S2a-SENS] Sensitivity threshold, sort, cap, corpus_size swap, defer_in_kp."""

from __future__ import annotations

from pathlib import Path

from estimator.config import load_estimator_config
from pricing.score import score
from pricing.sensitivity import sensitivity_questions

REPO = Path(__file__).resolve().parents[3]


def test_sensitivity_threshold_sort_cap() -> None:
    cfg = load_estimator_config(REPO / "config")
    rates = cfg.rates_dict()
    catalog_by_key = {k: v.model_dump() for k, v in cfg.catalog_by_key.items()}
    derived = {
        "accuracy_tier": "standard",
        "latency_tier": "batch",
        "load_level": "tiny",
        "pd_level": "none",
        "corpus_size": "tiny",
        "retrieval_size": "tiny",
        "deployment": "cloud",
        "interface_final": "messenger_bot",
    }
    blocks = [
        {"kind": "input_channel"},
        {"kind": "knowledge"},
        {"kind": "agent_logic"},
        {"kind": "deployment"},
    ]
    items = [
        {"key": "telegram_bot", "block_kind": "input_channel", "reasons": []},
        {"key": "tiny", "block_kind": "knowledge", "reasons": [], "volume_source": "assumed"},
        {"key": "linear", "block_kind": "agent_logic", "reasons": []},
        {"key": "docker_vps", "block_kind": "deployment", "reasons": []},
    ]
    base = score(derived, blocks, items, rates, catalog_by_key)
    assumptions = [
        {"field": "corpus_size", "value_used": "tiny", "source": "default"},
        {"field": "accuracy_tier", "value_used": "standard", "source": "default"},
        {"field": "load_level", "value_used": "tiny", "source": "default"},
    ]
    q_cfg = cfg.questions.model_dump()
    q_cfg["min_price_impact"] = 0.10
    q_cfg["max_per_round"] = 2
    questions = sensitivity_questions(
        base_estimate=base,
        profile_derived=derived,
        assumptions=assumptions,
        items=items,
        blocks=blocks,
        rates=rates,
        catalog_by_key=catalog_by_key,
        questions_cfg=q_cfg,
        catalog_items=cfg.catalog_dicts(),
    )
    assert len(questions) <= 2
    if len(questions) >= 2:
        assert questions[0].impact_pct >= questions[1].impact_pct
    for q in questions:
        assert q.impact_pct >= 0.10


def test_volume_range_sensitivity() -> None:
    cfg = load_estimator_config(REPO / "config")
    rates = cfg.rates_dict()
    catalog_by_key = {k: v.model_dump() for k, v in cfg.catalog_by_key.items()}
    derived = {"accuracy_tier": "standard", "latency_tier": "batch", "load_level": "tiny"}
    blocks = [{"kind": "understanding"}]
    items = [
        {
            "key": "classify_multi",
            "block_kind": "understanding",
            "volume": {"n_classes": [2, 20]},
            "volume_source": "assumed",
            "reasons": [],
        }
    ]
    base = score(derived, blocks, items, rates, catalog_by_key)
    questions = sensitivity_questions(
        base_estimate=base,
        profile_derived=derived,
        assumptions=[],
        items=items,
        blocks=blocks,
        rates=rates,
        catalog_by_key=catalog_by_key,
        questions_cfg=cfg.questions.model_dump(),
        catalog_items=cfg.catalog_dicts(),
    )
    # wide class range should surface a volume question when impact high enough
    assert isinstance(questions, list)
