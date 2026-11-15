"""[S2a-PRICE] Formula shapes, adds scope/cap, realtime scope for voice items only."""

from __future__ import annotations

from pricing.adds import compute_k_item
from pricing.formulas import item_hours


def test_base_per_unit() -> None:
    assert item_hours({"base": 15, "per_unit": 0, "units_included": 0}, None) == (15, 15)
    h = item_hours(
        {"base": 15, "per_unit": 4, "units_included": 1},
        {"n_classes": [3, 5]},
        volume_param="n_classes",
    )
    assert h == (15 + 4 * 2, 15 + 4 * 4)


def test_segments_and_matching_extra() -> None:
    segs = [
        {"from": 0, "to": 5, "base": 15, "per_unit": 0, "units_included": 0},
        {"from": 5, "to": 15, "base": 25, "per_unit": 0, "units_included": 0},
        {
            "from": 30,
            "to": None,
            "base": 45,
            "matching_extra": True,
        },
    ]
    assert item_hours({"segments": segs}, {"n_cat": [3, 3]}, volume_param="n_cat") == (15, 15)
    hi = item_hours(
        {"segments": segs},
        {"n_cat": [40, 40], "n_filters": [2, 2]},
        volume_param="n_cat",
    )
    # 45 + 3*min(10,40) + 2*max(0,40-10) + 2*2 = 45+30+60+4 = 139
    assert hi == (139.0, 139.0)


def test_tiers_and_manual() -> None:
    assert item_hours({"tiers": {"static": 8, "live": 16}}, {"corpus_updates": [0, 0]}) == (
        8,
        8,
    )
    assert item_hours({"manual": True}, None) is None


def test_scans_extra() -> None:
    h = item_hours(
        {"base": 4, "per_unit": 0, "units_included": 0, "scans_extra": 8},
        None,
        has_scans=True,
    )
    assert h == (12, 12)


def test_adds_scope_cap_and_realtime_items_only() -> None:
    adds = {
        "many_edge_cases": {"add": 0.3, "scope": ["agent_logic"]},
        "accuracy_high": {
            "add": 0.3,
            "scope": ["understanding", "agent_logic", "matching", "knowledge"],
        },
        "realtime_voice": {
            "add": 0.5,
            "scope": ["input_channel", "understanding", "output_channel"],
            "items": ["voice_sip", "stt_basic", "tts_voice"],
        },
        "fuzzy_rules": {"add": 0.3, "scope": ["*"]},
    }
    derived = {"latency_tier": "realtime_voice", "accuracy_tier": "high"}

    k_agent, applied = compute_k_item(
        block_kind="agent_logic",
        item_key="linear",
        reasons=[],
        profile_derived=derived,
        adds_cfg=adds,
        cap=2.5,
    )
    assert "realtime_voice" not in applied
    assert "accuracy_high" in applied
    assert k_agent == 1.3

    k_voice, applied_v = compute_k_item(
        block_kind="input_channel",
        item_key="voice_sip",
        reasons=[],
        profile_derived=derived,
        adds_cfg=adds,
        cap=2.5,
    )
    assert "realtime_voice" in applied_v
    assert k_voice == 1.5

    k_tg, applied_tg = compute_k_item(
        block_kind="input_channel",
        item_key="telegram_bot",
        reasons=[],
        profile_derived=derived,
        adds_cfg=adds,
        cap=2.5,
    )
    assert "realtime_voice" not in applied_tg
    assert k_tg == 1.0

    # cap
    k_cap, _ = compute_k_item(
        block_kind="agent_logic",
        item_key="multi_agent",
        reasons=["many_edge_cases", "fuzzy_rules"],
        profile_derived={"accuracy_tier": "critical", "latency_tier": "interactive"},
        adds_cfg={
            **adds,
            "accuracy_critical": {
                "add": 0.6,
                "scope": ["agent_logic"],
            },
            "interactive": {"add": 0.2, "scope": ["agent_logic"]},
        },
        cap=2.5,
    )
    # 1 + 0.3 + 0.3 + 0.6 + 0.2 = 2.4
    assert k_cap == 2.4
