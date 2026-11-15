"""[S2a_v2-SCORE] Unit hours √ scale, R-class amounts, reserve cap, client formatters."""

from __future__ import annotations

from pathlib import Path

import pytest

from estimator.config import load_estimator_config
from pricing.formatters import format_price_ru, format_term_ru
from pricing.score_units import score_units
from pricing.unit_hours import unit_hours

REPO = Path(__file__).resolve().parents[3]


def test_sqrt_volume_monotonic() -> None:
    cfg = {
        "key": "scenario_form",
        "kind": "scalable",
        "scale_param": "n_questions",
        "default_n": 5,
        "base_hours": 8,
        "exponent": 0.5,
    }
    h_small = unit_hours(cfg, {"n_questions": [5, 5]}, scale_exponent=0.5)
    h_mid = unit_hours(cfg, {"n_questions": [20, 20]}, scale_exponent=0.5)
    h_large = unit_hours(cfg, {"n_questions": [80, 80]}, scale_exponent=0.5)
    assert h_small[0] < h_mid[0] < h_large[0]
    assert h_small[1] < h_mid[1] < h_large[1]


def test_anchor_volume_monotonic() -> None:
    cfg = {
        "key": "anchored",
        "kind": "scalable",
        "scale_param": "n",
        "default_n": 10,
        "anchors": [
            {"n": 10, "hours": 4},
            {"n": 100, "hours": 12},
            {"n": 1000, "hours": 30},
        ],
    }
    a = unit_hours(cfg, {"n": [10, 10]})
    b = unit_hours(cfg, {"n": [100, 100]})
    c = unit_hours(cfg, {"n": [1000, 1000]})
    assert a[0] < b[0] < c[0]


def test_r_class_amounts_and_reserve_cap() -> None:
    est_cfg = load_estimator_config(REPO / "config")
    units_by_key = est_cfg.units_dicts()
    rates = est_cfg.rates_dict()
    r3_or_r4 = next(
        uid
        for uid, u in units_by_key.items()
        if u.get("rate_class") in ("R3", "R4") and u.get("kind") == "fixed"
    )
    units = [
        {"key": "dialog_engine", "source": "template"},
        {"key": r3_or_r4, "source": "template"},
    ]
    scored = score_units(
        {"complexity_tier": "S", "hard_node_count": 10, "accuracy_tier": "standard"},
        units,
        units_by_key,
        rates,
        org_unit_keys=est_cfg.normalize_policy.org_units,
    )
    by_id = {u.key: u for u in scored.units}
    assert by_id["dialog_engine"].rate_class == "R2"
    r2_rate = float(rates["rate_classes"]["R2"])
    assert by_id["dialog_engine"].amount[0] == pytest.approx(
        by_id["dialog_engine"].hours[0] * r2_rate
    )

    cap = float((rates.get("risk_reserve") or {}).get("cap") or 0.30)
    r34_h = sum(u.hours[0] for u in scored.units if u.rate_class in ("R3", "R4"))
    assert scored.reserve_h[0] == pytest.approx(r34_h * cap)
    assert scored.term_ru
    assert "₽" in scored.price_ru


def test_formatters_term_price_ru() -> None:
    assert "₽" in format_price_ru(85000, 90000)
    band = format_price_ru(85000, 90000)
    assert "–" in band or "-" in band
    term = format_term_ru(3, 4)
    assert "недел" in term


def test_score_determinism() -> None:
    est_cfg = load_estimator_config(REPO / "config")
    units = [
        {"key": "project_skeleton", "source": "template"},
        {"key": "dialog_engine", "source": "template"},
        {"key": "eval_set", "source": "template"},
        {"key": "handover", "source": "template"},
    ]
    derived = {"complexity_tier": "S", "hard_node_count": 0, "accuracy_tier": "standard"}
    a = score_units(
        derived,
        units,
        est_cfg.units_dicts(),
        est_cfg.rates_dict(),
        org_unit_keys=est_cfg.normalize_policy.org_units,
    )
    b = score_units(
        derived,
        units,
        est_cfg.units_dicts(),
        est_cfg.rates_dict(),
        org_unit_keys=est_cfg.normalize_policy.org_units,
    )
    assert a.to_dict() == b.to_dict()
