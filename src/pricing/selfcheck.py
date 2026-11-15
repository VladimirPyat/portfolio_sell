"""Analog self-check ratios and optional primary=analogs override."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pricing.score import AnalogCheck, Estimate


def apply_analog_selfcheck(
    estimate: Estimate,
    analog_lookup: Mapping[str, Any],
    *,
    rates: Mapping[str, Any],
    selfcheck: Mapping[str, Any],
) -> Estimate:
    """Attach analog_check; set review_flag above_market; optionally swap primary to analogs."""
    n = int(analog_lookup.get("n_similar") or 0)
    conf = str(analog_lookup.get("confidence") or "low")
    responses = int(analog_lookup.get("responses_total") or 0)
    med_budget = analog_lookup.get("median_budget_max")
    med_days = analog_lookup.get("median_days_max")

    price_mid = (estimate.price[0] + estimate.price[1]) / 2.0
    days_mid = (estimate.days[0] + estimate.days[1]) / 2.0
    ratio_price = (price_mid / float(med_budget)) if med_budget else None
    ratio_days = (days_mid / float(med_days)) if med_days else None

    flags = list(estimate.review_flags)
    max_ratio = float(selfcheck.get("max_ratio", 1.5))
    min_resp = int(selfcheck.get("min_responses", 10))
    if (
        ratio_price is not None
        and ratio_price > max_ratio
        and responses >= min_resp
    ):
        flags.append("above_market")

    check = AnalogCheck(
        n_similar=n,
        confidence=conf,
        ratio_price=ratio_price,
        ratio_days=ratio_days,
        responses_total=responses,
        median_budget_max=float(med_budget) if med_budget is not None else None,
        median_days_max=float(med_days) if med_days is not None else None,
    )

    price = estimate.price
    weeks = estimate.weeks
    days = estimate.days
    primary = str(rates.get("primary") or "effort")
    if primary == "analogs" and med_budget is not None and med_days is not None:
        # early-period option: take analog medians as primary numbers
        step = float(rates["rounding"]["price"])
        price_v = round(float(med_budget) / step) * step if step else float(med_budget)
        price = (price_v, price_v)
        days_v = float(med_days)
        days = (days_v, days_v)
        hpw = float(rates["hours_per_week"])
        hpd = float(rates["hours_per_day"])
        # weeks from days via hours_per_day and hours_per_week
        timeline_h = days_v * hpd
        w = max(int(rates["rounding"]["min_weeks"]), int(round(timeline_h / hpw)))
        weeks = (w, w)

    confidence = estimate.confidence
    if conf == "low" and n == 0:
        confidence = "low" if "empty_estimate" in flags else estimate.confidence

    return Estimate(
        blocks=estimate.blocks,
        dev_h=estimate.dev_h,
        test_h=estimate.test_h,
        pre_contract_h=estimate.pre_contract_h,
        fixes_h=estimate.fixes_h,
        total_h=estimate.total_h,
        price=price,
        weeks=weeks,
        days=days,
        min_price_applied=estimate.min_price_applied,
        price_mid_raw=estimate.price_mid_raw,
        assumptions=estimate.assumptions,
        basis=estimate.basis,
        review_flags=sorted(set(flags)),
        analog_check=check,
        confidence=confidence,
    )
