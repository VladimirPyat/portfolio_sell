"""[S2a-STACK] Stack matching: first match, ≤2 options, fallback for every catalog item."""

from __future__ import annotations

from estimator.config import EstimatorConfig
from estimator.schemas import ProfileDerived, ProfileFacts, WorkItem
from estimator.stack_rules import match_stack


def test_every_catalog_item_has_fallback(estimator_cfg: EstimatorConfig) -> None:
    """Config cross-check already enforces this; re-assert via match_stack on each item."""
    derived = ProfileDerived()
    facts = ProfileFacts()
    missing: list[str] = []
    for it in estimator_cfg.catalog.items:
        choices = match_stack(
            blocks=[{"kind": it.block_kind}],
            items=[
                WorkItem(
                    block_kind=it.block_kind,
                    key=it.key,
                    volume=None,
                    volume_source="assumed",
                    reasons=[],
                    evidence=None,
                )
            ],
            derived=derived,
            facts=facts,
            catalog=estimator_cfg.stack,
        )
        hit = next((c for c in choices if c.item_key == it.key), None)
        if hit is None or not hit.options:
            missing.append(f"{it.block_kind}:{it.key}")
    assert missing == []


def test_options_capped_at_two(estimator_cfg: EstimatorConfig) -> None:
    derived = ProfileDerived()
    facts = ProfileFacts()
    # find an entry that might have options; assert match_stack never returns >2
    for it in estimator_cfg.catalog.items[:20]:
        choices = match_stack(
            blocks=[{"kind": it.block_kind}],
            items=[WorkItem(block_kind=it.block_kind, key=it.key)],
            derived=derived,
            facts=facts,
            catalog=estimator_cfg.stack,
        )
        for c in choices:
            assert len(c.options) <= 2


def test_first_match_wins(estimator_cfg: EstimatorConfig) -> None:
    """Exact item_key entry preferred over wildcard when both match."""
    derived = ProfileDerived(retrieval_size="tiny", deployment="cloud")
    facts = ProfileFacts()
    choices = match_stack(
        blocks=[{"kind": "knowledge"}],
        items=[WorkItem(block_kind="knowledge", key="tiny")],
        derived=derived,
        facts=facts,
        catalog=estimator_cfg.stack,
    )
    assert choices
    assert choices[0].item_key == "tiny"
    assert choices[0].options
