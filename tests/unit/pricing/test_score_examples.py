"""[S2a-SCORE] Worked examples A/B, overheads, timeline, rounding, min price, determinism.

After calibration (2026-11-03) absolute hours/price of seed A/B are no longer frozen —
assert structure, k_item scope, and that totals track rate / k_agent.
"""

from __future__ import annotations

from pathlib import Path

from estimator.config import load_estimator_config
from pricing.score import score

REPO = Path(__file__).resolve().parents[3]


def _catalog_rates():
    cfg = load_estimator_config(REPO / "config")
    return cfg.rates_dict(), {k: v.model_dump() for k, v in cfg.catalog_by_key.items()}


def test_worked_example_a_multi_agent() -> None:
    rates, catalog = _catalog_rates()
    derived = {"accuracy_tier": "high", "latency_tier": "batch", "load_level": "tiny"}
    blocks = [
        {"kind": "input_channel"},
        {"kind": "agent_logic"},
        {"kind": "integrations"},
        {"kind": "quality"},
        {"kind": "deployment"},
    ]
    items = [
        {"key": "telegram_bot", "block_kind": "input_channel", "reasons": []},
        {
            "key": "multi_agent",
            "block_kind": "agent_logic",
            "volume": {"n_agents": [3, 3]},
            "reasons": ["many_edge_cases"],
        },
        {"key": "amocrm", "block_kind": "integrations", "reasons": []},
        {"key": "eval_dataset", "block_kind": "quality", "volume": {"n_examples": [100, 100]}},
        {"key": "docker_vps", "block_kind": "deployment", "reasons": []},
    ]
    est = score(derived, blocks, items, rates, catalog)
    assert est.total_h[0] > 0
    step = rates["rounding"]["price"]
    expected = int(round(est.total_h[0] * rates["rate"] / step) * step)
    assert est.price[0] == expected
    assert est.weeks[0] >= 1
    assert est.pre_contract_h == 14  # 8 + 2*3 functional
    logic = next(b for b in est.blocks if b.kind == "agent_logic")
    assert logic.items[0].k_item > 1.0  # many_edge_cases + accuracy_high
    bot = next(b for b in est.blocks if b.kind == "input_channel")
    assert bot.items[0].k_item == 1.0


def test_worked_example_b_voice_bot() -> None:
    rates, catalog = _catalog_rates()
    derived = {
        "accuracy_tier": "standard",
        "latency_tier": "realtime_voice",
        "load_level": "tiny",
    }
    blocks = [
        {"kind": "input_channel"},
        {"kind": "understanding"},
        {"kind": "agent_logic"},
        {"kind": "knowledge"},
        {"kind": "output_channel"},
        {"kind": "deployment"},
    ]
    items = [
        {"key": "voice_sip", "block_kind": "input_channel", "reasons": []},
        {"key": "stt_basic", "block_kind": "understanding", "reasons": []},
        {"key": "linear", "block_kind": "agent_logic", "reasons": []},
        {"key": "tiny", "block_kind": "knowledge", "reasons": []},
        {"key": "tts_voice", "block_kind": "output_channel", "reasons": []},
        {"key": "docker_vps", "block_kind": "deployment", "reasons": []},
    ]
    est = score(derived, blocks, items, rates, catalog)
    assert est.total_h[0] > 0
    assert est.price[0] >= rates["min_project_price"]
    logic = next(b for b in est.blocks if b.kind == "agent_logic")
    assert logic.items[0].k_item == 1.0
    voice = next(b for b in est.blocks if b.kind == "input_channel")
    assert voice.items[0].k_item == 1.5


def test_min_price_and_empty() -> None:
    rates, catalog = _catalog_rates()
    est = score(
        {"accuracy_tier": "standard"},
        [{"kind": "input_channel"}],
        [],
        rates,
        catalog,
    )
    assert est.min_price_applied is True
    assert est.price == (30000, 30000)
    assert "empty_estimate" in est.review_flags


def test_volume_range_produces_band() -> None:
    rates, catalog = _catalog_rates()
    est = score(
        {"accuracy_tier": "standard"},
        [{"kind": "understanding"}],
        [
            {
                "key": "classify_multi",
                "block_kind": "understanding",
                "volume": {"n_classes": [2, 6]},
                "reasons": [],
            }
        ],
        rates,
        catalog,
    )
    assert est.total_h[0] < est.total_h[1]
    assert est.price[0] <= est.price[1]


def test_determinism() -> None:
    rates, catalog = _catalog_rates()
    derived = {"accuracy_tier": "high"}
    blocks = [{"kind": "input_channel"}, {"kind": "agent_logic"}]
    items = [
        {"key": "telegram_bot", "block_kind": "input_channel", "reasons": []},
        {
            "key": "multi_agent",
            "block_kind": "agent_logic",
            "volume": {"n_agents": [3, 3]},
            "reasons": ["many_edge_cases"],
        },
    ]
    a = score(derived, blocks, items, rates, catalog)
    b = score(derived, blocks, items, rates, catalog)
    assert a.to_dict() == b.to_dict()


def test_rounding() -> None:
    rates, catalog = _catalog_rates()
    est = score(
        {"accuracy_tier": "standard"},
        [{"kind": "input_channel"}],
        [{"key": "telegram_bot", "block_kind": "input_channel", "reasons": []}],
        rates,
        catalog,
    )
    assert est.price[0] % 1000 == 0
    assert est.weeks[0] >= 1
