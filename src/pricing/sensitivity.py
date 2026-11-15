"""Price-sensitivity → clarification questions (no LLM)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from pricing.score import Estimate, score


@dataclass(frozen=True)
class Question:
    key: str
    text_ru: str
    default_used: str | list[int] | None
    impact_pct: float
    direction: str  # up | down | either
    kind: str = "profile"  # profile | volume

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "text_ru": self.text_ru,
            "default_used": self.default_used,
            "impact_pct": self.impact_pct,
            "direction": self.direction,
            "kind": self.kind,
        }


RescoreFn = Callable[[Mapping[str, Any], Sequence[Mapping[str, Any]]], Estimate]


def sensitivity_questions(
    *,
    base_estimate: Estimate,
    profile_derived: Mapping[str, Any],
    assumptions: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    blocks: Sequence[Mapping[str, Any]],
    rates: Mapping[str, Any],
    catalog_by_key: Mapping[str, Mapping[str, Any]],
    questions_cfg: Mapping[str, Any],
    catalog_items: Sequence[Mapping[str, Any]],
    rescore: RescoreFn | None = None,
) -> list[Question]:
    """Re-score with alternative profile values / volume ends; return capped questions."""
    min_impact = float(questions_cfg.get("min_price_impact", 0.10))
    max_per = int(questions_cfg.get("max_per_round", 40))
    field_cfg: Mapping[str, Any] = questions_cfg.get("fields") or {}
    volume_texts: Mapping[str, str] = questions_cfg.get("volume_params") or {}

    price_mid = (base_estimate.price[0] + base_estimate.price[1]) / 2.0
    if price_mid <= 0:
        price_mid = 1.0

    def default_rescore(
        derived: Mapping[str, Any], new_items: Sequence[Mapping[str, Any]]
    ) -> Estimate:
        return score(
            derived,
            blocks,
            new_items,
            rates,
            catalog_by_key,
            assumptions=assumptions,
        )

    do_rescore = rescore or default_rescore
    found: list[Question] = []

    assumed_fields = {
        str(a.get("field")) for a in assumptions if a.get("field")
    }

    # Profile field alternatives for assumed / defaulted fields only
    for field, spec in field_cfg.items():
        if field not in assumed_fields and field not in (
            "corpus_size",
            "pd_level",
            "load_level",
            "accuracy_tier",
            "latency_tier",
            "interface_final",
            "deploy_explicit",
            "labeled_data",
        ):
            continue
        # only ask when the field was assumed (default) or is in assumptions
        if field not in assumed_fields:
            continue
        alts = list(spec.get("alternatives") or [])
        current = profile_derived.get(field)
        # map deploy_explicit / labeled_data from facts via derived aliases
        if current is None and field == "deploy_explicit":
            current = profile_derived.get("deployment")
        default_used = str(current) if current is not None else None
        best_impact = 0.0
        direction = "either"
        for alt in alts:
            if str(alt) == str(current):
                continue
            derived2 = dict(profile_derived)
            derived2[field] = alt
            # corpus_size change → swap knowledge item via profile_link
            new_items = _swap_linked_items(items, catalog_items, field, str(alt))
            alt_est = do_rescore(derived2, new_items)
            alt_mid = (alt_est.price[0] + alt_est.price[1]) / 2.0
            impact = abs(alt_mid - price_mid) / price_mid
            if impact > best_impact:
                best_impact = impact
                direction = "up" if alt_mid > price_mid else "down"
        if best_impact >= min_impact:
            found.append(
                Question(
                    key=field,
                    text_ru=str(spec.get("text_ru") or field),
                    default_used=default_used,
                    impact_pct=round(best_impact * 100.0, 1),
                    direction=direction,
                    kind="profile",
                )
            )

    # Volume ranges → impact from min vs max end
    for raw in items:
        volume = raw.get("volume")
        if not isinstance(volume, dict):
            continue
        for param, rng in volume.items():
            if not isinstance(rng, (list, tuple)) or len(rng) < 2:
                continue
            lo, hi = int(rng[0]), int(rng[1])
            if lo == hi:
                continue
            text = volume_texts.get(str(param), f"Уточните {param}")
            # rescore at low end and high end of this param only
            items_lo = _with_volume(items, raw["key"], str(param), [lo, lo])
            items_hi = _with_volume(items, raw["key"], str(param), [hi, hi])
            est_lo = do_rescore(profile_derived, items_lo)
            est_hi = do_rescore(profile_derived, items_hi)
            mid_lo = (est_lo.price[0] + est_lo.price[1]) / 2.0
            mid_hi = (est_hi.price[0] + est_hi.price[1]) / 2.0
            impact = abs(mid_hi - mid_lo) / price_mid
            if impact >= min_impact:
                found.append(
                    Question(
                        key=f"volume:{raw['key']}:{param}",
                        text_ru=text,
                        default_used=[lo, hi],
                        impact_pct=round(impact * 100.0, 1),
                        direction="up" if mid_hi > mid_lo else "down",
                        kind="volume",
                    )
                )

    found.sort(key=lambda q: q.impact_pct, reverse=True)
    return found[:max_per]


def _swap_linked_items(
    items: Sequence[Mapping[str, Any]],
    catalog_items: Sequence[Mapping[str, Any]],
    field: str,
    value: str,
) -> list[Mapping[str, Any]]:
    """Replace items that have profile_link on `field` with the catalog key for `value`."""
    link_map: dict[str, str] = {}
    for cat in catalog_items:
        link = cat.get("profile_link") or {}
        if link.get("field") == field:
            link_map[str(link.get("value"))] = str(cat["key"])
    target_key = link_map.get(value)
    if not target_key:
        return list(items)
    linked_keys = set(link_map.values())
    out: list[Mapping[str, Any]] = []
    replaced = False
    for it in items:
        if it["key"] in linked_keys:
            if not replaced:
                new_it = dict(it)
                new_it["key"] = target_key
                # keep block_kind from catalog if present
                for cat in catalog_items:
                    if cat["key"] == target_key:
                        new_it["block_kind"] = cat["block_kind"]
                        break
                out.append(new_it)
                replaced = True
            # drop other linked variants
            continue
        out.append(it)
    return out


def _with_volume(
    items: Sequence[Mapping[str, Any]],
    key: str,
    param: str,
    rng: list[int],
) -> list[Mapping[str, Any]]:
    out: list[Mapping[str, Any]] = []
    for it in items:
        if it["key"] != key:
            out.append(it)
            continue
        new_it = dict(it)
        vol = dict(it.get("volume") or {})
        vol[param] = rng
        new_it["volume"] = vol
        out.append(new_it)
    return out
