"""Phase 1 research stub: custom_unit + flags (no network)."""

from __future__ import annotations

from estimator.schemas import UnitPlan, UnitPlanEntry


def apply_research_stub(
    plan: UnitPlan,
    *,
    complexity_tier: str = "M",
) -> UnitPlan:
    """If plan is empty / free unmatched, add custom_unit sized by tier."""
    if plan.entries:
        return plan
    size = {"S": "S", "M": "M", "L": "L"}.get(complexity_tier.upper(), "M")
    entry = UnitPlanEntry(
        key="custom_unit",
        volume=None,
        volume_source="default",
        source="custom",
        custom_size=size,
    )
    flags = sorted(set(plan.flags + ["custom_unit", "manual_review", "research_stub"]))
    return UnitPlan(entries=[entry], flags=flags, custom_sizes={"custom_unit": size})
