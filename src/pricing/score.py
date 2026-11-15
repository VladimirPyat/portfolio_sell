"""Full estimate formula: items → dev / test / pre-contract / fixes → price / weeks."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from pricing.adds import compute_k_item
from pricing.formulas import item_hours

CODE_OVERHEAD_KINDS = frozenset({"quality", "pd_measures", "deployment"})


@dataclass(frozen=True)
class ScoredItem:
    key: str
    volume: dict[str, list[int]] | None
    k_item: float
    adds: list[str]
    hours: tuple[float, float]
    manual: bool = False


@dataclass(frozen=True)
class ScoredBlock:
    kind: str
    items: list[ScoredItem]
    hours: tuple[float, float]


@dataclass(frozen=True)
class AnalogCheck:
    n_similar: int = 0
    confidence: str = "low"
    ratio_price: float | None = None
    ratio_days: float | None = None
    responses_total: int = 0
    median_budget_max: float | None = None
    median_days_max: float | None = None


@dataclass(frozen=True)
class Estimate:
    blocks: list[ScoredBlock]
    dev_h: tuple[float, float]
    test_h: tuple[float, float]
    pre_contract_h: float
    fixes_h: tuple[float, float]
    total_h: tuple[float, float]
    price: tuple[float, float]
    weeks: tuple[int, int]
    days: tuple[float, float]
    min_price_applied: bool
    price_mid_raw: float | None = None
    assumptions: list[dict[str, Any]] = field(default_factory=list)
    basis: list[str] = field(default_factory=list)
    review_flags: list[str] = field(default_factory=list)
    analog_check: AnalogCheck = field(default_factory=AnalogCheck)
    confidence: str = "medium"

    def to_dict(self) -> dict[str, Any]:
        return {
            "blocks": [
                {
                    "kind": b.kind,
                    "items": [
                        {
                            "key": it.key,
                            "volume": it.volume,
                            "k_item": it.k_item,
                            "adds": it.adds,
                            "hours": list(it.hours),
                            "manual": it.manual,
                        }
                        for it in b.items
                    ],
                    "hours": list(b.hours),
                }
                for b in self.blocks
            ],
            "dev_h": list(self.dev_h),
            "test_h": list(self.test_h),
            "pre_contract_h": self.pre_contract_h,
            "fixes_h": list(self.fixes_h),
            "total_h": list(self.total_h),
            "price": list(self.price),
            "weeks": list(self.weeks),
            "days": list(self.days),
            "min_price_applied": self.min_price_applied,
            "price_mid_raw": self.price_mid_raw,
            "assumptions": list(self.assumptions),
            "basis": list(self.basis),
            "review_flags": list(self.review_flags),
            "analog_check": {
                "n_similar": self.analog_check.n_similar,
                "confidence": self.analog_check.confidence,
                "ratio_price": self.analog_check.ratio_price,
                "ratio_days": self.analog_check.ratio_days,
                "responses_total": self.analog_check.responses_total,
            },
            "confidence": self.confidence,
        }


def _round_hours(value: float, step: float) -> float:
    if step <= 0:
        return value
    return round(value / step) * step


def _round_price(value: float, step: float) -> float:
    if step <= 0:
        return value
    return round(value / step) * step


def _round_weeks(value: float, step: float, min_weeks: int) -> int:
    if step <= 0:
        w = int(round(value))
    else:
        w = int(round(value / step) * step)
    return max(min_weeks, w)


def score(
    profile_derived: Mapping[str, Any],
    blocks: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    rates: Mapping[str, Any],
    catalog_by_key: Mapping[str, Mapping[str, Any]],
    *,
    assumptions: Sequence[Mapping[str, Any]] | None = None,
    has_scans: bool = False,
) -> Estimate:
    """Compute Estimate from validated work items + profile derived fields."""
    adds_cfg = rates["adds"]
    cap = float(rates["cap"])
    k_agent = float(rates["k_agent"])
    accuracy = str(profile_derived.get("accuracy_tier") or "standard")
    test_share = float(rates["test_share"][accuracy])
    fix_share = float(rates["fix_share"])
    pre_base = float(rates["pre_contract"]["base"])
    pre_per = float(rates["pre_contract"]["per_block"])
    rate = float(rates["rate"])
    min_price = float(rates["min_project_price"])
    buffer = float(rates["buffer"])
    hpw = float(rates["hours_per_week"])
    hpd = float(rates["hours_per_day"])
    rounding = rates["rounding"]
    hours_step = float(rounding["hours"])
    price_step = float(rounding["price"])
    weeks_step = float(rounding["weeks"])
    min_weeks = int(rounding["min_weeks"])
    primary = str(rates.get("primary") or "effort")

    basis: list[str] = ["formula_v1", f"k_agent:{k_agent}", f"rate:{rate}", f"primary:{primary}"]
    review_flags: list[str] = []

    by_block: dict[str, list[ScoredItem]] = {}
    for raw in items:
        key = str(raw["key"])
        cat = catalog_by_key.get(key)
        if cat is None:
            continue
        block_kind = str(raw.get("block_kind") or cat["block_kind"])
        volume = raw.get("volume")
        vol_dict: dict[str, list[int]] | None = None
        if isinstance(volume, dict):
            vol_dict = {str(k): [int(v[0]), int(v[1])] for k, v in volume.items()}
        reasons = [str(r) for r in (raw.get("reasons") or [])]
        # filter reasons to allowed
        allowed = set(cat.get("allowed_reasons") or [])
        reasons = [r for r in reasons if not allowed or r in allowed]

        k_item, applied = compute_k_item(
            block_kind=block_kind,
            item_key=key,
            reasons=reasons,
            profile_derived=profile_derived,
            adds_cfg=adds_cfg,
            cap=cap,
        )
        hours_cfg = cat["hours"]
        raw_h = item_hours(
            hours_cfg,
            vol_dict,
            volume_param=cat.get("volume_param"),
            extra_volume=vol_dict,
            has_scans=has_scans,
        )
        if raw_h is None:
            review_flags.append("manual_review")
            scored = ScoredItem(
                key=key, volume=vol_dict, k_item=1.0, adds=[], hours=(0.0, 0.0), manual=True
            )
        else:
            lo, hi = raw_h
            scored = ScoredItem(
                key=key,
                volume=vol_dict,
                k_item=k_item,
                adds=applied,
                hours=(
                    _round_hours(lo * k_item, hours_step),
                    _round_hours(hi * k_item, hours_step),
                ),
            )
        by_block.setdefault(block_kind, []).append(scored)

    # preserve block order from `blocks`, then leftovers
    ordered_kinds: list[str] = []
    for b in blocks:
        kind = str(b["kind"] if isinstance(b, Mapping) else getattr(b, "kind", ""))
        if kind and kind not in ordered_kinds:
            ordered_kinds.append(kind)
    for kind in by_block:
        if kind not in ordered_kinds:
            ordered_kinds.append(kind)

    scored_blocks: list[ScoredBlock] = []
    item_sum_lo = item_sum_hi = 0.0
    any_item = False
    for kind in ordered_kinds:
        block_items = by_block.get(kind, [])
        if not block_items and kind not in CODE_OVERHEAD_KINDS:
            review_flags.append("unmatched_block")
        blo = sum(it.hours[0] for it in block_items)
        bhi = sum(it.hours[1] for it in block_items)
        scored_blocks.append(
            ScoredBlock(kind=kind, items=block_items, hours=(blo, bhi))
        )
        item_sum_lo += blo
        item_sum_hi += bhi
        if block_items:
            any_item = True

    if not any_item:
        review_flags.append("empty_estimate")

    functional = [k for k in ordered_kinds if k not in CODE_OVERHEAD_KINDS]
    n_functional = len(functional)
    pre_contract = pre_base + pre_per * n_functional

    dev_lo = item_sum_lo * k_agent
    dev_hi = item_sum_hi * k_agent
    test_lo = dev_lo * test_share
    test_hi = dev_hi * test_share
    fixes_lo = dev_lo * fix_share
    fixes_hi = dev_hi * fix_share

    total_lo = dev_lo + test_lo + pre_contract + fixes_lo
    total_hi = dev_hi + test_hi + pre_contract + fixes_hi

    total_lo = _round_hours(total_lo, hours_step)
    total_hi = _round_hours(total_hi, hours_step)
    dev_lo_r = _round_hours(dev_lo, hours_step)
    dev_hi_r = _round_hours(dev_hi, hours_step)
    test_lo_r = _round_hours(test_lo, hours_step)
    test_hi_r = _round_hours(test_hi, hours_step)
    fixes_lo_r = _round_hours(fixes_lo, hours_step)
    fixes_hi_r = _round_hours(fixes_hi, hours_step)

    price_lo_raw = total_lo * rate
    price_hi_raw = total_hi * rate
    price_mid_raw = (price_lo_raw + price_hi_raw) / 2.0

    price_lo = max(min_price, price_lo_raw)
    price_hi = max(min_price, price_hi_raw)
    min_applied = price_lo <= min_price + 1e-9 or (not any_item)
    if not any_item:
        price_lo = price_hi = min_price
        total_lo = total_hi = _round_hours(min_price / rate, hours_step) if rate else 0.0
        price_mid_raw = min_price

    price_lo = _round_price(price_lo, price_step)
    price_hi = _round_price(price_hi, price_step)

    timeline_lo = (dev_lo + test_lo) * buffer
    timeline_hi = (dev_hi + test_hi) * buffer
    weeks_lo = _round_weeks(timeline_lo / hpw, weeks_step, min_weeks)
    weeks_hi = _round_weeks(timeline_hi / hpw, weeks_step, min_weeks)
    days_lo = timeline_lo / hpd
    days_hi = timeline_hi / hpd

    confidence = "low" if "empty_estimate" in review_flags else "medium"

    return Estimate(
        blocks=scored_blocks,
        dev_h=(dev_lo_r, dev_hi_r),
        test_h=(test_lo_r, test_hi_r),
        pre_contract_h=pre_contract,
        fixes_h=(fixes_lo_r, fixes_hi_r),
        total_h=(total_lo, total_hi),
        price=(price_lo, price_hi),
        weeks=(weeks_lo, weeks_hi),
        days=(days_lo, days_hi),
        min_price_applied=min_applied,
        price_mid_raw=price_mid_raw,
        assumptions=[dict(a) for a in (assumptions or [])],
        basis=basis,
        review_flags=sorted(set(review_flags)),
        confidence=confidence,
    )
