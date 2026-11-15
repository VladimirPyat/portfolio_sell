"""Pure derivation of Profile.derived from ProfileFacts + config (project_profile.md)."""

from __future__ import annotations

from typing import Any, Literal

from estimator.config import EstimatorConfig, ProfileFileCfg
from estimator.schemas import (
    Assumption,
    ClientTechVerdict,
    DeclineReason,
    Profile,
    ProfileDerived,
    ProfileFacts,
)
from estimator.stack_rules import client_tech_verdicts


def derive_profile(
    facts: ProfileFacts,
    cfg: EstimatorConfig,
    *,
    prompt_version: str | None = None,
    model: str | None = None,
) -> Profile:
    """Apply defaults, gate, PD / load / deployment / accuracy / latency / interface rules."""
    pcfg = cfg.profile
    flags: list[str] = []
    assumptions: list[Assumption] = []

    def take(field: str, fact_value: Any, confidence: str) -> Any:
        defaults = pcfg.defaults
        if fact_value is None or confidence == "unknown" or fact_value == "unknown":
            used = defaults.get(field)
            assumptions.append(
                Assumption(field=field, value_used=used, source="default")
            )
            return used
        if confidence == "inferred":
            assumptions.append(
                Assumption(field=field, value_used=fact_value, source="inferred")
            )
        return fact_value

    ai_scope = take("ai_scope", facts.ai_scope.value, facts.ai_scope.confidence) or "ai_core"
    functions_count = take(
        "functions_count", facts.functions_count.value, facts.functions_count.confidence
    )
    rules_clarity = take(
        "rules_clarity", facts.rules_clarity.value, facts.rules_clarity.confidence
    )
    custom_training = take(
        "custom_training", facts.custom_training.value, facts.custom_training.confidence
    )
    corpus_size = take(
        "corpus_size", facts.corpus_size.value, facts.corpus_size.confidence
    )
    corpus_updates = take(
        "corpus_updates", facts.corpus_updates.value, facts.corpus_updates.confidence
    )
    labeled_data = take(
        "labeled_data", facts.labeled_data.value, facts.labeled_data.confidence
    )
    deploy_explicit = take(
        "deploy_explicit", facts.deploy_explicit.value, facts.deploy_explicit.confidence
    )
    interface = take("interface", facts.interface.value, facts.interface.confidence)
    _ = (functions_count, rules_clarity, custom_training, corpus_updates, labeled_data)

    pd_level = derive_pd_level(facts, pcfg)
    if facts.pd_signals.confidence == "unknown" and not (facts.pd_signals.value or []):
        assumptions.append(Assumption(field="pd_level", value_used=pd_level, source="default"))

    load_level = derive_load_level(facts, pcfg)
    if (
        facts.load_signals.confidence == "unknown"
        and not (facts.load_signals.value or [])
        and facts.requests_per_day.value is None
        and facts.users_per_day.value is None
    ):
        assumptions.append(
            Assumption(field="load_level", value_used=load_level, source="default")
        )

    accuracy_tier = derive_accuracy_tier(facts, pcfg)
    if facts.accuracy_signals.confidence == "unknown" and not (
        facts.accuracy_signals.value or []
    ):
        assumptions.append(
            Assumption(field="accuracy_tier", value_used=accuracy_tier, source="default")
        )

    latency_tier = derive_latency_tier(facts, pcfg)
    if facts.latency_signals.confidence == "unknown" and not (
        facts.latency_signals.value or []
    ):
        assumptions.append(
            Assumption(field="latency_tier", value_used=latency_tier, source="default")
        )

    interface_final, ui_flags = derive_interface_final(interface, facts, pcfg)
    flags.extend(ui_flags)
    if facts.interface.confidence == "unknown":
        # already assumed via take(); also track interface_final
        pass
    else:
        # if downgraded, note assumption
        if interface_final != interface:
            assumptions.append(
                Assumption(
                    field="interface_final",
                    value_used=interface_final,
                    source="inferred",
                )
            )

    deployment = derive_deployment(
        deploy_explicit=str(deploy_explicit or "none"),
        pd_level=pd_level,
        load_level=load_level,
        facts=facts,
        pcfg=pcfg,
    )
    if facts.deploy_explicit.confidence == "unknown":
        assumptions.append(
            Assumption(field="deploy_explicit", value_used=deploy_explicit, source="default")
        )

    retrieval_size = str(corpus_size) if corpus_size else None
    if retrieval_size == "tiny":
        # RAG trap checked via client_tech
        pass

    gate, decline_reason, gate_flags = derive_gate(facts, pcfg, ai_scope=str(ai_scope))
    flags.extend(gate_flags)

    primary = facts.task_types.primary
    if ai_scope in ("ai_core", "ai_partial") and not primary:
        flags.append("other_ai")
    if primary == "other_ai":
        flags.append("other_ai")

    project_type = derive_project_type(facts, cfg)
    if project_type == "free":
        flags.append("free_type")

    hard_nodes = derive_hard_nodes(
        facts,
        cfg,
        pd_level=pd_level,
        deployment=deployment,
        accuracy_tier=accuracy_tier,
        latency_tier=latency_tier,
        load_level=load_level,
        project_type=project_type,
        custom_training=str(custom_training or "none"),
    )
    complexity_tier = derive_complexity_tier(
        facts, cfg, project_type=project_type, hard_nodes=hard_nodes
    )
    kp_mode = derive_kp_mode(
        cfg,
        project_type=project_type,
        hard_nodes=hard_nodes,
        complexity_tier=complexity_tier,
        flags=flags,
        pd_level=pd_level,
    )

    derived = ProfileDerived(
        gate=gate,
        decline_reason=decline_reason,
        pd_level=pd_level,
        load_level=load_level,
        deployment=deployment,
        accuracy_tier=accuracy_tier,
        latency_tier=latency_tier,
        interface_final=str(interface_final or "messenger_bot"),
        retrieval_size=retrieval_size,
        client_tech_verdicts=[],
        project_type=project_type,
        hard_nodes=hard_nodes,
        hard_node_count=len(hard_nodes),
        complexity_tier=complexity_tier,
        kp_mode=kp_mode,
    )

    # client-tech verdicts need derived.retrieval_size etc.
    verdicts = client_tech_verdicts(facts, derived, cfg.stack)
    derived = derived.model_copy(update={"client_tech_verdicts": verdicts})
    if any(v.note_key == "rag_not_needed_tiny" for v in verdicts):
        flags.append("rag_trap")

    return Profile(
        facts=facts,
        derived=derived,
        assumptions=assumptions,
        flags=sorted(set(flags)),
        prompt_version=prompt_version,
        model=model,
    )


def derive_gate(
    facts: ProfileFacts,
    pcfg: ProfileFileCfg,
    *,
    ai_scope: str,
) -> tuple[Literal["estimate", "decline"], DeclineReason | None, list[str]]:
    flags: list[str] = []
    # v5 gate signals (prefer explicit)
    signal = facts.gate_signal.value
    if signal in ("content_generation", "unclear"):
        return "decline", "other", flags
    if signal == "no_ai":
        return "decline", "not_ai", flags
    if signal == "scam_illegal":
        return "decline", "illegal", flags
    if signal == "stack_not_supported":
        return "decline", "stack_not_supported", flags

    if ai_scope == "no_ai":
        return "decline", "not_ai", flags
    if ai_scope == "out_of_scope":
        raw = facts.out_of_scope_reason.value or "other"
        reason: DeclineReason
        if raw in ("not_ai", "stack_not_supported", "illegal", "other"):
            reason = raw  # type: ignore[assignment]
        else:
            reason = "other"
        return "decline", reason, flags

    lang = facts.client_language.value
    required = bool(facts.client_language.required)
    if required and lang and lang not in pcfg.allowed_languages and lang != "none":
        return "decline", "stack_not_supported", flags
    return "estimate", None, flags


def derive_project_type(facts: ProfileFacts, cfg: EstimatorConfig) -> str:
    """Resolve v5 project_type from facts, modality×mode, or legacy task_types map."""
    types_cfg = cfg.types
    known = set(types_cfg.types) | {"free"}
    explicit = facts.project_type.value
    if explicit and explicit in known:
        return str(explicit)

    modality = facts.modality.value
    mode = facts.mode.value
    if modality and mode:
        for row in types_cfg.type_matrix:
            if row.get("modality") == modality and row.get("mode") == mode:
                pt = row.get("project_type")
                if pt in known:
                    return str(pt)

    primary = facts.task_types.primary
    if primary:
        mapped = types_cfg.legacy_type_map.get(primary)
        if mapped and mapped in known:
            return mapped
        if primary in known:
            return primary
    return "free"


def derive_hard_nodes(
    facts: ProfileFacts,
    cfg: EstimatorConfig,
    *,
    pd_level: str,
    deployment: str,
    accuracy_tier: str,
    latency_tier: str,
    load_level: str,
    project_type: str,
    custom_training: str,
) -> list[str]:
    ctx = {
        "pd_level": pd_level,
        "deployment": deployment,
        "accuracy_tier": accuracy_tier,
        "latency_tier": latency_tier,
        "volume": {"tiny": "low", "medium": "medium", "high": "high"}.get(load_level, "low"),
        "project_type": project_type,
        "custom_training": custom_training,
        "integration_kind": facts.integration_kind.value or "documented",
    }
    nodes: list[str] = []
    for rule in cfg.types.hard_node_rules:
        when = rule.get("when") or {}
        if all(ctx.get(str(k)) == v for k, v in when.items()):
            nodes.append(str(rule.get("id") or "node"))
    return nodes


def derive_complexity_tier(
    facts: ProfileFacts,
    cfg: EstimatorConfig,
    *,
    project_type: str,
    hard_nodes: list[str],
) -> str:
    types_cfg = cfg.types
    tcfg = types_cfg.types.get(project_type)
    points = len(hard_nodes)
    tags = facts.type_tags.value or {}
    if tcfg is not None:
        for name, spec in tcfg.tags.items():
            val = tags.get(name) if isinstance(tags, dict) else None
            if val is None:
                val = spec.default
            if isinstance(val, list) and val:
                val = val[0]
            points += int(spec.points.get(str(val), 0))
    # extras
    ints = list(facts.integrations.value or [])
    if len(ints) > 1:
        points += len(ints) - 1
    if facts.integration_kind.value in ("undocumented", "legacy"):
        points += 1
    s_max = int(types_cfg.complexity.get("s_max", 2))
    m_max = int(types_cfg.complexity.get("m_max", 5))
    if points <= s_max:
        return "S"
    if points <= m_max:
        return "M"
    return "L"


def derive_kp_mode(
    cfg: EstimatorConfig,
    *,
    project_type: str,
    hard_nodes: list[str],
    complexity_tier: str,
    flags: list[str],
    pd_level: str,
) -> str:
    rules = cfg.types.kp_mode_rules or {}
    if project_type in set(rules.get("complex_if_project_types") or []):
        return "complex_conditions"
    if any(f in set(rules.get("complex_if_flags") or []) for f in flags):
        return "complex_conditions"
    if pd_level == "sensitive":
        return "complex_conditions"
    ge = int(rules.get("complex_if_hard_nodes_ge") or 3)
    if len(hard_nodes) >= ge:
        return "complex_conditions"
    if rules.get("complex_if_tier_l_and_hard") and complexity_tier == "L" and hard_nodes:
        return "complex_conditions"
    return "standard"


def derive_pd_level(facts: ProfileFacts, pcfg: ProfileFileCfg) -> str:
    signals = list(facts.pd_signals.value or [])
    sensitive = set(pcfg.sensitive_pd_signals) or {
        "healthcare",
        "biometrics",
        "minors",
        "finance_docs",
    }
    if any(s in sensitive for s in signals):
        return "sensitive"
    if signals:
        return "ordinary"
    return str(pcfg.defaults.get("pd_level") or "none")


def derive_load_level(facts: ProfileFacts, pcfg: ProfileFileCfg) -> str:
    req = facts.requests_per_day.value
    users = facts.users_per_day.value
    number = req if req is not None else users
    if number is not None:
        n = float(number)
        if n <= pcfg.load_tiny_max:
            return "tiny"
        if n <= pcfg.load_medium_max:
            return "medium"
        return "high"

    signals = list(facts.load_signals.value or [])
    levels = []
    load_map = pcfg.signal_maps.get("load_signals") or {}
    for s in signals:
        if s in load_map:
            levels.append(load_map[s])
        elif s == "continuous_stream":
            levels.append("high")
    order = {"tiny": 0, "medium": 1, "high": 2}
    if levels:
        return max(levels, key=lambda x: order.get(x, 0))
    return str(pcfg.defaults.get("load_level") or "tiny")


def derive_accuracy_tier(facts: ProfileFacts, pcfg: ProfileFileCfg) -> str:
    signals = list(facts.accuracy_signals.value or [])
    critical = set(pcfg.critical_accuracy_signals) or {
        "security_access",
        "legal_medical_finance_decisions",
        "identification",
    }
    high = set(pcfg.high_accuracy_signals) or {"money_actions", "document_checks"}
    if any(s in critical for s in signals):
        return "critical"
    if any(s in high for s in signals):
        return "high"
    amap = pcfg.signal_maps.get("accuracy_signals") or {}
    mapped = [amap[s] for s in signals if s in amap]
    if "critical" in mapped:
        return "critical"
    if "high" in mapped:
        return "high"
    return str(pcfg.defaults.get("accuracy_tier") or "standard")


def derive_latency_tier(facts: ProfileFacts, pcfg: ProfileFileCfg) -> str:
    signals = list(facts.latency_signals.value or [])
    lmap = pcfg.signal_maps.get("latency_signals") or {}
    order = [
        "realtime_voice",
        "realtime_vision",
        "interactive",
        "streamed_long",
        "near_batch",
        "batch",
    ]
    rank = {k: i for i, k in enumerate(order)}
    found: list[str] = []
    for s in signals:
        if s in lmap:
            found.append(lmap[s])
    if facts.fps_required.value is not None and float(facts.fps_required.value) > 0:
        found.append("realtime_vision")
    if found:
        return min(found, key=lambda x: rank.get(x, 99))

    primary = facts.task_types.primary
    if primary and primary in pcfg.task_types:
        return pcfg.task_types[primary].default_latency
    return str(pcfg.defaults.get("latency_tier") or "batch")


def derive_interface_final(
    interface: Any,
    facts: ProfileFacts,
    pcfg: ProfileFileCfg,
) -> tuple[str, list[str]]:
    flags: list[str] = []
    iface = str(interface or pcfg.defaults.get("interface") or "messenger_bot")
    signals = list(facts.rich_ui_signals.value or [])
    if iface == "rich_web_app" and len(signals) < pcfg.rich_ui_min_signals:
        flags.append("rich_ui_downgraded")
        return "simple_web", flags
    return iface, flags


def derive_deployment(
    *,
    deploy_explicit: str,
    pd_level: str,
    load_level: str,
    facts: ProfileFacts,
    pcfg: ProfileFileCfg,
) -> str:
    # explicit wins
    if deploy_explicit == "on_prem_required":
        return _on_prem(load_level, facts, pcfg)
    if deploy_explicit == "ru_only":
        return "ru_cloud"
    if deploy_explicit == "cloud_ok":
        if pd_level == "sensitive":
            return _on_prem(load_level, facts, pcfg)
        if pd_level == "ordinary":
            return "ru_cloud"
        return "cloud"

    # derived
    if pd_level == "sensitive" or "biometrics" in (facts.pd_signals.value or []):
        return _on_prem(load_level, facts, pcfg)
    if pd_level == "ordinary":
        return "ru_cloud"
    if load_level == "high":
        # offer on-prem as the chosen default when high load
        return _on_prem(load_level, facts, pcfg)
    return "cloud"


def _on_prem(load_level: str, facts: ProfileFacts, pcfg: ProfileFileCfg) -> str:
    if load_level == "tiny":
        return "on_prem_cpu"
    # GPU only if on-prem AND model load needs it at >= min_load
    min_load = pcfg.gpu_rule.min_load
    order = {"tiny": 0, "medium": 1, "high": 2}
    needs_gpu = False
    # heuristic: voice_bot / video / local ASR/vision task types at medium+
    primary = facts.task_types.primary
    gpu_types = {"voice_bot", "video_analytics", "speech_to_text", "face_identification"}
    if primary in gpu_types and order.get(load_level, 0) >= order.get(min_load, 1):
        needs_gpu = True
    if needs_gpu:
        return "on_prem_gpu"
    return "on_prem_cpu"


def code_added_blocks(
    profile: Profile,
    cfg: EstimatorConfig,
) -> list[tuple[str, str, list[str]]]:
    """Return list of (kind, purpose_ru, item_keys) to inject after LLM blocks."""
    derived = profile.derived
    out: list[tuple[str, str, list[str]]] = []

    # quality by accuracy
    if derived.accuracy_tier in ("high", "critical"):
        quality_keys = ["eval_dataset"]
        if derived.accuracy_tier == "critical":
            quality_keys.extend(["multi_model_crosscheck", "human_in_loop_flow"])
        title = cfg.blocks.code_kinds.get("quality")
        purpose = title.title_ru if title else "Качество"
        out.append(("quality", purpose, quality_keys))

    # pd_measures
    if derived.pd_level == "ordinary":
        out.append(("pd_measures", "Меры ПД", ["pd_ordinary"]))
    elif derived.pd_level == "sensitive":
        pd_keys = ["pd_sensitive"]
        if "biometrics" in (profile.facts.pd_signals.value or []):
            pd_keys.append("biometrics")
        out.append(("pd_measures", "Меры ПД", pd_keys))

    # deployment always unless inside_client_system
    if derived.interface_final != "inside_client_system":
        deploy_keys: list[str] = []
        if derived.deployment == "on_prem_gpu":
            deploy_keys.append("gpu_server")
        elif derived.deployment in ("on_prem_cpu",):
            deploy_keys.append("client_server")
        else:
            deploy_keys.append("docker_vps")
        if derived.load_level == "high" or derived.accuracy_tier == "critical":
            deploy_keys.append("monitoring_basic")
        title = cfg.blocks.code_kinds.get("deployment")
        purpose = title.title_ru if title else "Развёртывание"
        out.append(("deployment", purpose, deploy_keys))

    return out


# re-export for type checkers
__all__ = [
    "ClientTechVerdict",
    "code_added_blocks",
    "derive_profile",
]
