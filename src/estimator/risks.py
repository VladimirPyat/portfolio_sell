"""Risk gate: emit catalog risks only when profile/TZ signals score ≥ threshold."""

from __future__ import annotations

from collections.abc import Mapping

from estimator.config import EstimatorConfig, RisksFileCfg
from estimator.schemas import Profile
from proposal.kp_schema import KpRisk


def select_risks(
    profile: Profile,
    cfg: EstimatorConfig,
    *,
    scores: Mapping[str, float] | None = None,
) -> list[KpRisk]:
    """Filter closed risk catalog. Never invent keys outside risks.yaml."""
    risks_cfg: RisksFileCfg = cfg.risks
    signal_bag = _collect_signals(profile)
    scores = scores or {}
    out: list[KpRisk] = []
    for item in risks_cfg.risks:
        hit = sum(1 for s in item.signals if s in signal_bag)
        if hit <= 0 and item.key not in scores:
            continue
        base = hit / max(1, len(item.signals))
        score = float(scores.get(item.key, base))
        thr = item.min_score if item.min_score is not None else risks_cfg.default_threshold
        threshold = float(thr)
        if score < threshold:
            continue
        out.append(
            KpRisk(
                key=item.key,
                title=item.title_ru,
                evidence=item.evidence_template,
                action=item.action_template,
            )
        )
        if len(out) >= int(risks_cfg.max_risks):
            break
    return out


def _collect_signals(profile: Profile) -> set[str]:
    bag: set[str] = set()
    bag.update(str(s) for s in (profile.facts.pd_signals.value or []))
    bag.update(str(s) for s in (profile.facts.accuracy_signals.value or []))
    bag.update(str(s) for s in (profile.facts.latency_signals.value or []))
    if profile.derived.pd_level == "sensitive":
        bag.add("pd_sensitive")
    if profile.derived.deployment in ("on_prem", "on_prem_cpu", "on_prem_gpu"):
        bag.add("on_prem")
    if profile.derived.deployment == "on_prem_gpu":
        bag.add("gpu")
        bag.add("on_prem_gpu")
    if profile.derived.latency_tier == "realtime_voice":
        bag.add("realtime_voice")
    if profile.facts.integration_kind.value in ("undocumented", "legacy"):
        bag.add(str(profile.facts.integration_kind.value))
    tags = profile.facts.type_tags.value or {}
    if isinstance(tags, Mapping):
        for v in tags.values():
            if isinstance(v, list):
                bag.update(str(x) for x in v)
            elif v is not None:
                bag.add(str(v))
    for node in profile.derived.hard_nodes:
        bag.add(node)
    return bag
