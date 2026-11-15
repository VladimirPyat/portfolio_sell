"""Composer scoring: units → hours × R-class → price / term (scoring.md)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from pricing.formatters import format_price_ru, format_term_ru
from pricing.score import AnalogCheck, Estimate
from pricing.unit_hours import unit_hours

ORG_LAYERS = frozenset({"Ops"})


@dataclass(frozen=True)
class ScoredUnit:
    key: str
    volume: dict[str, list[int]] | None
    hours: tuple[float, float]
    rate_class: str
    amount: tuple[float, float]
    source: str = "template"
    is_org: bool = False


@dataclass(frozen=True)
class UnitsEstimate:
    units: list[ScoredUnit]
    stages_internal: dict[str, Any]
    dev_h: tuple[float, float]
    org_h: tuple[float, float]
    reserve_h: tuple[float, float]
    fixes_h: tuple[float, float]
    test_h: tuple[float, float]
    total_h: tuple[float, float]
    price: tuple[float, float]
    weeks: tuple[int, int]
    days: tuple[float, float]
    term_ru: str
    price_ru: str
    min_price_applied: bool
    assumptions: list[dict[str, Any]] = field(default_factory=list)
    basis: list[str] = field(default_factory=list)
    review_flags: list[str] = field(default_factory=list)
    analog_check: AnalogCheck = field(default_factory=AnalogCheck)
    confidence: str = "medium"

    def to_dict(self) -> dict[str, Any]:
        return {
            "units": [
                {
                    "key": u.key,
                    "volume": u.volume,
                    "hours": list(u.hours),
                    "rate_class": u.rate_class,
                    "amount": list(u.amount),
                    "source": u.source,
                    "is_org": u.is_org,
                }
                for u in self.units
            ],
            "stages_internal": self.stages_internal,
            "dev_h": list(self.dev_h),
            "org_h": list(self.org_h),
            "reserve_h": list(self.reserve_h),
            "fixes_h": list(self.fixes_h),
            "test_h": list(self.test_h),
            "total_h": list(self.total_h),
            "price": list(self.price),
            "weeks": list(self.weeks),
            "days": list(self.days),
            "term_ru": self.term_ru,
            "price_ru": self.price_ru,
            "min_price_applied": self.min_price_applied,
            "assumptions": list(self.assumptions),
            "basis": list(self.basis),
            "review_flags": list(self.review_flags),
            "analog_check": {
                "n_similar": self.analog_check.n_similar,
                "confidence": self.analog_check.confidence,
                "ratio_price": self.analog_check.ratio_price,
                "ratio_days": self.analog_check.ratio_days,
                "responses_total": self.analog_check.responses_total,
                "median_budget_max": self.analog_check.median_budget_max,
                "median_days_max": self.analog_check.median_days_max,
            },
            "confidence": self.confidence,
            # legacy-shaped aliases for shared helpers
            "blocks": [],
            "pre_contract_h": self.org_h[0],
        }

    def as_estimate(self) -> Estimate:
        """Adapter for selfcheck / sensitivity that expect Estimate."""
        return Estimate(
            blocks=[],
            dev_h=self.dev_h,
            test_h=self.test_h,
            pre_contract_h=self.org_h[0],
            fixes_h=self.fixes_h,
            total_h=self.total_h,
            price=self.price,
            weeks=self.weeks,
            days=self.days,
            min_price_applied=self.min_price_applied,
            assumptions=list(self.assumptions),
            basis=list(self.basis),
            review_flags=list(self.review_flags),
            analog_check=self.analog_check,
            confidence=self.confidence,
        )


def score_units(
    profile_derived: Mapping[str, Any],
    units: Sequence[Mapping[str, Any]],
    units_by_key: Mapping[str, Mapping[str, Any]],
    rates: Mapping[str, Any],
    *,
    org_unit_keys: Sequence[str] | None = None,
    assumptions: Sequence[Mapping[str, Any]] | None = None,
    custom_sizes: Mapping[str, str] | None = None,
) -> UnitsEstimate:
    """Deterministic unit scoring. Hours/₽ never from LLM."""
    rate_classes: Mapping[str, float] = rates.get("rate_classes") or {
        "R1": 1000,
        "R2": 1500,
        "R3": 2000,
        "R4": 2500,
        "org_s": 1000,
        "org_m": 1200,
        "org_l": 1500,
    }
    tier = str(profile_derived.get("complexity_tier") or "S")
    org_by_tier = rates.get("org_rate_by_tier") or {"S": "org_s", "M": "org_m", "L": "org_l"}
    org_class_default = str(org_by_tier.get(tier) or "org_s")
    rounding = rates.get("rounding") or {}
    hour_step = float(rounding.get("hours") or 0.1)
    price_step = float(rounding.get("price") or 1000)
    min_weeks = int(rounding.get("min_weeks") or 1)
    week_step = int(rounding.get("weeks") or 1)
    scale_exp = float(rates.get("scale_exponent") or 0.5)
    fix_share = float(rates.get("fix_share") or 0.1)
    buffer = float(rates.get("buffer") or 1.2)
    hpd = float(rates.get("hours_per_day") or 3)
    min_price = float(rates.get("min_project_price") or 0)
    prep = float(rates.get("prep_hours") or 8)
    reserve_cfg = rates.get("risk_reserve") or {}
    per_node = float(reserve_cfg.get("per_hard_node") or 0.10)
    reserve_cap = float(reserve_cfg.get("cap") or 0.30)
    reserve_classes = set(reserve_cfg.get("applies_to_classes") or ["R3", "R4"])
    hard_count = int(profile_derived.get("hard_node_count") or 0)
    org_keys = set(org_unit_keys or [])

    accuracy = str(profile_derived.get("accuracy_tier") or "standard")
    test_share_map = rates.get("test_share") or {}
    test_share = float(test_share_map.get(accuracy, test_share_map.get("standard", 0.1)))

    scored: list[ScoredUnit] = []
    flags: list[str] = []
    sizes = custom_sizes or {}

    for entry in units:
        key = str(entry.get("key") or "")
        cfg = units_by_key.get(key)
        if cfg is None:
            flags.append("unknown_unit")
            continue
        vol = entry.get("volume")
        vol_d = dict(vol) if isinstance(vol, Mapping) else None
        hrs = unit_hours(
            cfg,
            vol_d,
            scale_exponent=scale_exp,
            custom_size=sizes.get(key),
            hour_step=hour_step,
        )
        rc = str(entry.get("rate_class_override") or cfg.get("rate_class") or "R2")
        if str(rc).startswith("org_"):
            # track project tier for org-class units when catalog says org_*
            if rc in ("org_s", "org_m", "org_l"):
                rc = org_class_default if key in org_keys or cfg.get("layer") in ORG_LAYERS else rc
        rate = float(rate_classes.get(rc, rate_classes.get("R2", 1500)))
        amount = (hrs[0] * rate, hrs[1] * rate)
        is_org = key in org_keys or str(cfg.get("rate_class") or "").startswith("org")
        scored.append(
            ScoredUnit(
                key=key,
                volume=vol_d if vol_d is None else {k: list(v) for k, v in vol_d.items()},
                hours=hrs,
                rate_class=rc,
                amount=amount,
                source=str(entry.get("source") or "template"),
                is_org=is_org,
            )
        )

    def sum_pair(vals: list[tuple[float, float]]) -> tuple[float, float]:
        if not vals:
            return (0.0, 0.0)
        return (sum(a for a, _ in vals), sum(b for _, b in vals))

    org_pairs = [u.hours for u in scored if u.is_org]
    dev_pairs = [u.hours for u in scored if not u.is_org]
    # prep is organizational overhead not listed as a unit
    org_h = sum_pair(org_pairs)
    org_h = (org_h[0] + prep, org_h[1] + prep)
    dev_h = sum_pair(dev_pairs)

    r34 = [u.hours for u in scored if u.rate_class in reserve_classes]
    r34_sum = sum_pair(r34)
    reserve_mult = min(reserve_cap, per_node * hard_count)
    reserve_h = (r34_sum[0] * reserve_mult, r34_sum[1] * reserve_mult)

    fixes_h = (dev_h[0] * fix_share, dev_h[1] * fix_share)
    # extended test for M/L or accuracy≥high
    tier_u = tier.upper()
    if tier_u in ("M", "L") or accuracy in ("high", "critical"):
        test_h = (dev_h[0] * test_share, dev_h[1] * test_share)
    else:
        test_h = (0.0, 0.0)

    total_h = (
        org_h[0] + dev_h[0] + reserve_h[0] + fixes_h[0] + test_h[0],
        org_h[1] + dev_h[1] + reserve_h[1] + fixes_h[1] + test_h[1],
    )

    amount_sum = sum_pair([u.amount for u in scored])
    # reserve priced at blended R3 if present else R2
    reserve_rate = float(rate_classes.get("R3", 2000))
    r2 = float(rate_classes.get("R2", 1500))
    org_rate = float(rate_classes.get(org_class_default, 1000))
    amount_sum = (
        amount_sum[0] + reserve_h[0] * reserve_rate + fixes_h[0] * r2
        + test_h[0] * r2 + prep * org_rate,
        amount_sum[1] + reserve_h[1] * reserve_rate + fixes_h[1] * r2
        + test_h[1] * r2 + prep * org_rate,
    )

    def round_price(p: float) -> float:
        if price_step <= 0:
            return p
        return round(p / price_step) * price_step

    price_raw = (amount_sum[0], amount_sum[1])
    min_applied = False
    price = (round_price(price_raw[0]), round_price(price_raw[1]))
    if price[0] < min_price:
        price = (min_price, max(min_price, price[1]))
        min_applied = True
    if price[1] < price[0]:
        price = (price[0], price[0])

    # calendar excludes prep and fixes
    cal_h = (
        max(0.0, total_h[0] - prep - fixes_h[0]) * buffer,
        max(0.0, total_h[1] - prep - fixes_h[1]) * buffer,
    )
    days = (cal_h[0] / hpd, cal_h[1] / hpd)
    weeks_f = (days[0] / 5.0, days[1] / 5.0)

    def round_weeks(w: float) -> int:
        w_i = int(max(min_weeks, round(w / week_step) * week_step))
        return max(min_weeks, w_i)

    weeks = (round_weeks(weeks_f[0]), round_weeks(weeks_f[1]))
    if weeks[1] < weeks[0]:
        weeks = (weeks[0], weeks[0])

    term_ru = format_term_ru(weeks[0], weeks[1], days_lo=days[0], days_hi=days[1])
    price_ru = format_price_ru(price[0], price[1])

    # stage splits (internal labels for KP fill)
    mid = (total_h[0] + total_h[1]) / 2.0
    stages_internal = {
        "mvp": {"share": 0.45, "hours_mid": round(mid * 0.45, 1)},
        "demo": {"share": 0.25, "hours_mid": round(mid * 0.25, 1)},
        "handover": {"share": 0.30, "hours_mid": round(mid * 0.30, 1)},
    }

    return UnitsEstimate(
        units=scored,
        stages_internal=stages_internal,
        dev_h=dev_h,
        org_h=org_h,
        reserve_h=reserve_h,
        fixes_h=fixes_h,
        test_h=test_h,
        total_h=total_h,
        price=price,
        weeks=weeks,
        days=days,
        term_ru=term_ru,
        price_ru=price_ru,
        min_price_applied=min_applied,
        assumptions=[dict(a) for a in (assumptions or [])],
        basis=["units", "rate_classes"],
        review_flags=sorted(set(flags)),
    )
