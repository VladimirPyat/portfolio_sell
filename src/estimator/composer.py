"""Type template + tag rules → UnitPlan (no hours)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from estimator.config import EstimatorConfig, NormalizePolicyCfg, TypesFileCfg
from estimator.research_stub import apply_research_stub
from estimator.schemas import Profile, UnitPlan, UnitPlanEntry


def compose(
    profile: Profile,
    *,
    extras: Sequence[str] | None = None,
    cfg: EstimatorConfig,
) -> UnitPlan:
    """Build unit list from type skeleton + tag rules + policy + ≤2 llm_extra."""
    types_cfg = cfg.types
    policy = cfg.normalize_policy
    units_by_key = cfg.units_by_key
    derived = profile.derived
    project_type = derived.project_type or "free"
    flags: list[str] = []
    entries: list[UnitPlanEntry] = []
    seen: set[str] = set()

    def add(key: str, *, source: str, volume: dict[str, list[int]] | None = None) -> None:
        if key in seen:
            return
        if key not in units_by_key:
            flags.append(f"unknown_unit:{key}")
            return
        seen.add(key)
        vol = volume
        u = units_by_key[key]
        if vol is None and u.kind == "scalable" and u.scale_param and u.default_n is not None:
            vol = {u.scale_param: [int(u.default_n), int(u.default_n)]}
        entries.append(
            UnitPlanEntry(
                key=key,
                volume=vol,
                volume_source="default" if vol else None,
                source=source,  # type: ignore[arg-type]
            )
        )

    # common units
    for key in types_cfg.common_units:
        add(key, source="template")

    type_cfg = types_cfg.types.get(project_type)
    tags = _effective_tags(profile, type_cfg, types_cfg)

    if type_cfg is not None:
        for key in type_cfg.skeleton_units:
            add(key, source="template")
        for rule in type_cfg.tag_rules:
            if _rule_matches(rule.get("when") or {}, tags):
                for uk in rule.get("add_units") or []:
                    add(str(uk), source="tag")

    # channels / integrations from facts + policy maps
    _add_channels(profile, policy, add, flags)
    _add_integrations(profile, policy, add, flags)

    # code-added / policy units
    _add_policy_units(profile, policy, add)

    # llm extras (≤2, validated)
    cap = int(policy.llm_extra_cap)
    extra_list = [str(x) for x in (extras or []) if str(x)]
    if len(extra_list) > cap:
        flags.append("llm_extra_truncated")
        extra_list = extra_list[:cap]
    for key in extra_list:
        if key not in units_by_key:
            flags.append(f"llm_extra_unknown:{key}")
            continue
        add(key, source="llm_extra")

    plan = UnitPlan(entries=entries, flags=flags)
    if project_type == "free" and not any(
        e.source in ("tag", "llm_extra", "template") and e.key != "eval_set" for e in entries
    ):
        # free without meaningful match → research stub
        plan = apply_research_stub(plan, complexity_tier=derived.complexity_tier)
    elif not plan.entries:
        plan = apply_research_stub(plan, complexity_tier=derived.complexity_tier)

    # accuracy high → human review when catalog has it
    if derived.accuracy_tier in ("high", "critical") and "human_review_queue" in units_by_key:
        if "human_review_queue" not in {e.key for e in plan.entries}:
            plan.entries.append(
                UnitPlanEntry(
                    key="human_review_queue",
                    volume=None,
                    volume_source=None,
                    source="policy",
                )
            )

    return plan


def _effective_tags(
    profile: Profile,
    type_cfg: Any,
    types_cfg: TypesFileCfg,
) -> dict[str, str]:
    tags: dict[str, str] = {}
    # from facts.type_tags if present
    raw = profile.facts.type_tags.value or {}
    if isinstance(raw, Mapping):
        for k, v in raw.items():
            if isinstance(v, list) and v:
                tags[str(k)] = str(v[0])
            elif v is not None:
                tags[str(k)] = str(v)
    # defaults from type config
    if type_cfg is not None:
        for name, spec in (type_cfg.tags or {}).items():
            if name not in tags:
                tags[name] = str(spec.default)
    # common derived mirrors
    tags.setdefault("volume", _volume_from_load(profile.derived.load_level))
    tags.setdefault("accuracy", profile.derived.accuracy_tier)
    _ = types_cfg
    return tags


def _volume_from_load(load_level: str) -> str:
    return {"tiny": "low", "medium": "medium", "high": "high"}.get(load_level, "low")


def _rule_matches(when: Mapping[str, Any], tags: Mapping[str, str]) -> bool:
    for key, expect in when.items():
        actual = tags.get(str(key))
        if isinstance(expect, Mapping) and "in" in expect:
            if actual not in set(expect["in"]):
                return False
        elif str(actual) != str(expect):
            return False
    return True


def _add_channels(
    profile: Profile,
    policy: NormalizePolicyCfg,
    add: Any,
    flags: list[str],
) -> None:
    channels = list(profile.facts.channels.value or [])
    if not channels:
        # integrations may include messengers → handled elsewhere
        return
    max_c = int(policy.max_channels)
    if len(channels) > max_c:
        flags.append("channels_truncated")
        channels = channels[:max_c]
    for ch in channels:
        key = policy.channel_by_name.get(str(ch).lower())
        if key:
            add(key, source="tag")


def _add_integrations(
    profile: Profile,
    policy: NormalizePolicyCfg,
    add: Any,
    flags: list[str],
) -> None:
    ints = list(profile.facts.integrations.value or [])
    max_i = int(policy.max_integrations)
    if len(ints) > max_i:
        flags.append("integrations_truncated")
        ints = ints[:max_i]
    for name in ints:
        key = policy.integration_by_name.get(str(name).lower())
        if key:
            add(key, source="tag")


def _add_policy_units(profile: Profile, policy: NormalizePolicyCfg, add: Any) -> None:
    derived = profile.derived
    code = policy.code_added_units
    # PD
    if derived.pd_level == "sensitive" and "pd_sensitive" in code:
        add(code["pd_sensitive"], source="policy")
    elif derived.pd_level == "ordinary" and "pd_ordinary" in code:
        add(code["pd_ordinary"], source="policy")
    # deploy
    dep_key = policy.deploy_by_deployment.get(derived.deployment)
    if dep_key:
        add(dep_key, source="policy")
    # UI
    ui_key = policy.ui_by_interface.get(derived.interface_final)
    if ui_key:
        add(ui_key, source="policy")
    # multilingual
    langs = profile.facts.content_languages.value
    if langs and str(langs) in ("multi", "multilingual") and "multilingual" in code:
        add(code["multilingual"], source="policy")
