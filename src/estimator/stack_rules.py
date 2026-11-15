"""Deterministic stack selection from stack_catalog.yaml."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from estimator.config import StackCatalogCfg, StackEntryCfg, UnitsFileCfg
from estimator.schemas import (
    ClientTechVerdict,
    ProfileDerived,
    ProfileFacts,
    StackChoice,
    StackOption,
    UnitPlanEntry,
    WorkItem,
)


def match_stack(
    *,
    blocks: Sequence[Mapping[str, Any]],
    items: Sequence[WorkItem | Mapping[str, Any]],
    derived: ProfileDerived,
    facts: ProfileFacts,
    catalog: StackCatalogCfg,
) -> list[StackChoice]:
    """First matching entry per (block_kind, item_key); ≤ 2 options."""
    profile_ctx = _profile_context(derived, facts)
    choices: list[StackChoice] = []
    seen: set[tuple[str, str | None]] = set()

    item_list: list[tuple[str, str | None]] = []
    for it in items:
        if isinstance(it, WorkItem):
            item_list.append((it.block_kind, it.key))
        else:
            item_list.append((str(it["block_kind"]), str(it["key"])))
    # also cover blocks without items
    for b in blocks:
        kind = str(b["kind"] if isinstance(b, Mapping) else getattr(b, "kind", ""))
        if kind and not any(k == kind for k, _ in item_list):
            item_list.append((kind, None))

    for block_kind, item_key in item_list:
        key = (block_kind, item_key)
        if key in seen:
            continue
        seen.add(key)
        entry = _first_match(catalog.entries, block_kind, item_key, profile_ctx)
        if entry is None:
            continue
        options = [
            StackOption(
                stack_key=o.stack_key,
                title_ru=o.title_ru,
                rationale_key=o.rationale_key,
            )
            for o in entry.options[:2]
        ]
        choices.append(
            StackChoice(block_kind=block_kind, item_key=item_key, options=options)
        )
    return choices


def match_stack_units(
    *,
    units: Sequence[UnitPlanEntry | Mapping[str, Any]],
    derived: ProfileDerived,
    facts: ProfileFacts,
    catalog: StackCatalogCfg,
    units_cfg: UnitsFileCfg | None = None,
) -> list[StackChoice]:
    """Match stack options by unit key (item_key) for composer path."""
    profile_ctx = _profile_context(derived, facts)
    choices: list[StackChoice] = []
    seen: set[str] = set()
    layer_by_key: dict[str, str] = {}
    if units_cfg is not None:
        layer_by_key = {u.key: u.layer for u in units_cfg.units}

    for u in units:
        if isinstance(u, UnitPlanEntry):
            key = u.key
        else:
            key = str(u.get("key") or "")
        if not key or key in seen:
            continue
        seen.add(key)
        entry = _first_match_unit(catalog.entries, key, profile_ctx)
        layer = layer_by_key.get(key, "Logic")
        if entry is None:
            # No catalog row yet for this unit — layer label only (KP fill maps later).
            rationale = next(iter(catalog.rationales), "fastapi_default")
            choices.append(
                StackChoice(
                    block_kind=layer,
                    item_key=key,
                    options=[
                        StackOption(
                            stack_key=f"unit_{key}",
                            title_ru=key.replace("_", " "),
                            rationale_key=rationale,
                        )
                    ],
                )
            )
            continue
        options = [
            StackOption(
                stack_key=o.stack_key,
                title_ru=o.title_ru,
                rationale_key=o.rationale_key,
            )
            for o in entry.options[:2]
        ]
        choices.append(
            StackChoice(block_kind=entry.block_kind, item_key=key, options=options)
        )
    return choices


def _first_match_unit(
    entries: Sequence[StackEntryCfg],
    unit_key: str,
    ctx: Mapping[str, Any],
) -> StackEntryCfg | None:
    exact = [e for e in entries if e.item_key == unit_key]
    for entry in exact:
        if _when_match(entry.when, ctx):
            return entry
    return None


def client_tech_verdicts(
    facts: ProfileFacts,
    derived: ProfileDerived,
    catalog: StackCatalogCfg,
) -> list[ClientTechVerdict]:
    ctx = _profile_context(derived, facts)
    out: list[ClientTechVerdict] = []
    techs = list(facts.client_tech.value or [])
    for tech in techs:
        name = tech.name
        name_l = name.lower()
        verdicted = False
        for rule in catalog.client_tech:
            if not _patterns_hit(rule.pattern, name_l):
                continue
            if not _when_match(rule.when, ctx):
                continue
            out.append(
                ClientTechVerdict(name=name, verdict=rule.verdict, note_key=rule.note_key)
            )
            verdicted = True
            break
        if not verdicted:
            out.append(
                ClientTechVerdict(name=name, verdict="accept", note_key="client_tech_accept")
            )
    return out


def _profile_context(derived: ProfileDerived, facts: ProfileFacts) -> dict[str, Any]:
    return {
        "deployment": derived.deployment,
        "load_level": derived.load_level,
        "pd_level": derived.pd_level,
        "latency_tier": derived.latency_tier,
        "accuracy_tier": derived.accuracy_tier,
        "retrieval_size": derived.retrieval_size,
        "interface_final": derived.interface_final,
        "rules_clarity": facts.rules_clarity.value,
        "task_types.primary": facts.task_types.primary,
    }


def _first_match(
    entries: Sequence[StackEntryCfg],
    block_kind: str,
    item_key: str | None,
    ctx: Mapping[str, Any],
) -> StackEntryCfg | None:
    # prefer exact item_key, then *
    candidates = [
        e
        for e in entries
        if e.block_kind == block_kind
        and (e.item_key == item_key or e.item_key == "*")
    ]
    # sort exact before *
    candidates.sort(key=lambda e: 0 if e.item_key == item_key else 1)
    for entry in candidates:
        if _when_match(entry.when, ctx):
            return entry
    return None


def _when_match(when: Mapping[str, Any], ctx: Mapping[str, Any]) -> bool:
    if not when:
        return True
    for key, expected in when.items():
        actual = ctx.get(key)
        if isinstance(expected, list):
            if actual not in expected:
                return False
        elif actual != expected:
            return False
    return True


def _patterns_hit(patterns: Sequence[str], name_l: str) -> bool:
    return any(p.lower() in name_l for p in patterns)

