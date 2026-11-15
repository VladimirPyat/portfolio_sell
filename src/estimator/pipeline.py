"""Estimator pipeline steps 0–7a (estimate_pipeline.md). Default: composer (S2a_v2)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from analogs.index import AnalogsIndex, load_index
from analogs.lookup import lookup
from analogs.tags import build_analog_tags
from core.settings import EstimateConfig
from estimator.composer import compose
from estimator.config import EstimatorConfig
from estimator.input_prep import prepare_estimate_input
from estimator.normalize_items import normalize_work_items
from estimator.profile_rules import code_added_blocks, derive_profile
from estimator.risks import select_risks
from estimator.schemas import (
    BlockPlan,
    EstimateResult,
    Profile,
    QuestionOut,
    StepMeta,
    UnitPlanEntry,
    WorkItem,
)
from estimator.stack_rules import match_stack, match_stack_units
from estimator.steps import (
    LlmFactory,
    StepError,
    run_blocks_step,
    run_items_step,
    run_profile_step,
)
from pricing.score import score
from pricing.score_units import score_units
from pricing.selfcheck import apply_analog_selfcheck
from pricing.sensitivity import sensitivity_questions

log = logging.getLogger(__name__)

ClarificationPolicy = Literal["ask_now", "defer_in_kp"]
PipelineMode = Literal["composer", "legacy"]

_INPUT_FLAG = {
    "empty": "empty_tz",
    "too_long": "too_long",
    "too_many_answers": "too_many_answers",
    "answer_too_long": "answer_too_long",
    "empty_answer": "empty_answer",
}


@dataclass
class EstimatorDeps:
    llm_factory: LlmFactory
    config: EstimatorConfig
    runtime: EstimateConfig
    clock: Callable[[], float] = time.perf_counter
    analogs_index: AnalogsIndex | None = None
    repo_root: Path | None = None


def estimate(
    tz_text: str,
    *,
    policy: ClarificationPolicy | None = None,
    answers: Sequence[dict[str, str]] | None = None,
    deps: EstimatorDeps,
    pipeline: PipelineMode | None = None,
) -> EstimateResult:
    """Run estimate; default pipeline=composer (S2a_v2). Legacy behind flag."""
    cfg = deps.config
    runtime = deps.runtime
    clarification = policy or runtime.clarification_policy
    mode: PipelineMode = pipeline or getattr(runtime, "pipeline", None) or "composer"
    meta: list[StepMeta] = []
    t0 = deps.clock()

    prepared = prepare_estimate_input(
        tz_text,
        answers,
        max_tz_chars=runtime.max_tz_chars,
        max_answers=runtime.max_answers,
        max_answer_chars=runtime.max_answer_chars,
    )
    if isinstance(prepared, str):
        return EstimateResult(
            status="declined",
            decline_reason="other",
            flags=[_INPUT_FLAG[prepared]],
            clarification_policy=clarification,
            output_format=runtime.output_format,
            pipeline=mode,
            error=prepared,
        )
    redacted = prepared.text

    try:
        profile_client = deps.llm_factory("estimate_profile")
        facts, step_meta = run_profile_step(
            redacted, client=profile_client, cfg=cfg, votes=int(runtime.votes)
        )
        meta.append(step_meta)
        _log_step(step_meta)

        profile = derive_profile(
            facts,
            cfg,
            prompt_version=step_meta.prompt_version,
            model=step_meta.model,
        )

        if profile.derived.gate == "decline":
            result = EstimateResult(
                status="declined",
                decline_reason=profile.derived.decline_reason,
                profile=profile,
                flags=list(profile.flags),
                clarification_policy=clarification,
                output_format=runtime.output_format,
                pipeline=mode,
                meta=meta,
            )
            _log_done(result, deps.clock() - t0)
            return result

        if mode == "legacy":
            result = _estimate_legacy(
                redacted,
                profile=profile,
                clarification=clarification,
                deps=deps,
                meta=meta,
                t0=t0,
            )
        else:
            result = _estimate_composer(
                profile=profile,
                clarification=clarification,
                deps=deps,
                meta=meta,
                t0=t0,
            )
        return result

    except StepError as exc:
        log.warning("estimate_fail code=%s", exc.code)
        return EstimateResult(
            status="declined",
            decline_reason="other",
            flags=["provider_unavailable"],
            clarification_policy=clarification,
            output_format=runtime.output_format,
            pipeline=mode,
            meta=meta,
            error=exc.code,
        )


def _estimate_composer(
    *,
    profile: Profile,
    clarification: ClarificationPolicy,
    deps: EstimatorDeps,
    meta: list[StepMeta],
    t0: float,
) -> EstimateResult:
    cfg = deps.config
    runtime = deps.runtime

    unit_plan = compose(profile, extras=None, cfg=cfg)
    flags = list(profile.flags) + list(unit_plan.flags)

    units_payload = [e.model_dump() for e in unit_plan.entries]
    est = score_units(
        profile.derived.model_dump(),
        units_payload,
        cfg.units_dicts(),
        cfg.rates_dict(),
        org_unit_keys=cfg.normalize_policy.org_units,
        assumptions=[a.model_dump() for a in profile.assumptions],
        custom_sizes=unit_plan.custom_sizes,
    )

    # analogs self-check (internal)
    index = deps.analogs_index
    if index is None:
        root = deps.repo_root or cfg.config_dir.parent
        index_path = Path(cfg.analogs.index_path)
        if not index_path.is_absolute():
            index_path = root / index_path
        index = load_index(index_path)
    tags = build_analog_tags(profile)
    primary = profile.derived.project_type or ""
    family = ""
    legacy_primary = profile.facts.task_types.primary or ""
    if legacy_primary and legacy_primary in cfg.profile.task_types:
        family = cfg.profile.task_types[legacy_primary].family
    analog = lookup(
        index,
        category=primary or legacy_primary,
        family=family,
        tags=tags,
        cfg=cfg.analogs.model_dump(),
    )
    est_legacy = apply_analog_selfcheck(
        est.as_estimate(),
        analog.to_dict(),
        rates=cfg.rates_dict(),
        selfcheck=cfg.analogs.selfcheck,
    )
    est_dict = est.to_dict()
    est_dict["review_flags"] = sorted(
        set(list(est_dict.get("review_flags") or []) + list(est_legacy.review_flags))
    )
    est_dict["analog_check"] = {
        "n_similar": est_legacy.analog_check.n_similar,
        "confidence": est_legacy.analog_check.confidence,
        "ratio_price": est_legacy.analog_check.ratio_price,
        "ratio_days": est_legacy.analog_check.ratio_days,
        "responses_total": est_legacy.analog_check.responses_total,
        "median_budget_max": est_legacy.analog_check.median_budget_max,
        "median_days_max": est_legacy.analog_check.median_days_max,
    }
    if est_legacy.price != est.price:
        est_dict["price"] = list(est_legacy.price)
        # keep term/price_ru from units path; flag only
        est_dict["review_flags"] = sorted(
            set(est_dict["review_flags"] + ["analog_price_adjusted"])
        )

    stack = match_stack_units(
        units=unit_plan.entries,
        derived=profile.derived,
        facts=profile.facts,
        catalog=cfg.stack,
        units_cfg=cfg.units,
    )

    # Phase 1: open questions from assumptions (no legacy rescore); cap max_per_round
    q_out = _assumption_questions(profile, cfg)
    open_q: list[QuestionOut] = []
    ask_q: list[QuestionOut] = []
    if clarification == "defer_in_kp":
        open_q = q_out
    else:
        ask_q = q_out

    flags = sorted(set(flags + list(est_dict.get("review_flags") or [])))
    result = EstimateResult(
        status="estimated",
        profile=profile,
        units=list(unit_plan.entries),
        stack=stack,
        estimate=est_dict,
        questions=ask_q,
        open_questions=open_q,
        flags=flags,
        clarification_policy=clarification,
        output_format=runtime.output_format,
        pipeline="composer",
        meta=meta,
    )

    # KpDocument fill + plain-text render (no LLM on assembly)
    # Lazy imports avoid estimator ↔ proposal cycle at module load.
    from proposal.kp_fill import fill_kp_document
    from proposal.kp_text import render_kp_text

    risk_rows = select_risks(profile, cfg)
    result.risks = [r.model_dump() for r in risk_rows]
    slots = _kp_slots_deterministic(profile)
    try:
        root = deps.repo_root or cfg.config_dir.parent
        kp = fill_kp_document(
            result,
            cfg=cfg,
            repo_root=root,
            risks=risk_rows,
            slots=slots,
        )
        result.kp = kp.model_dump()
        result.kp_text = render_kp_text(kp)
    except Exception as exc:
        log.warning("kp_fill_fail err=%s", type(exc).__name__)
        flags = sorted(set(flags + ["kp_fill_failed"]))
        result.flags = flags

    _log_done(result, deps.clock() - t0)
    return result


def _kp_slots_deterministic(profile: Profile) -> dict:
    """Deterministic IO/proposals when estimate_kp_slots LLM is not used (Phase 1)."""
    derived = profile.derived
    channels = list(profile.facts.channels.value or [])
    inputs = []
    if channels:
        inputs.append(f"сообщения / данные через {', '.join(channels[:3])}")
    else:
        inputs.append(f"входные данные ({derived.project_type})")
    outputs = [f"результат для типа {derived.project_type}"]
    proposals = [
        {"topic": a.field, "proposal": f"принимаем: {a.value_used}"}
        for a in profile.assumptions[:4]
    ]
    return {"inputs": inputs, "outputs": outputs, "proposals": proposals}


def _assumption_questions(profile: Profile, cfg: EstimatorConfig) -> list[QuestionOut]:
    qcfg = cfg.questions
    max_per = int(qcfg.max_per_round)
    priority = list(qcfg.arch_priority) or list(qcfg.fields.keys())
    assumed = {a.field for a in profile.assumptions}
    out: list[QuestionOut] = []
    for key in priority:
        if key not in assumed and key not in qcfg.fields:
            continue
        if key not in qcfg.fields:
            continue
        field = qcfg.fields[key]
        default = next((a.value_used for a in profile.assumptions if a.field == key), None)
        out.append(
            QuestionOut(
                key=key,
                text_ru=field.text_ru,
                default_used=default,
                impact_pct=0.0,
                direction="either",
                kind="profile",
            )
        )
        if len(out) >= max_per:
            break
    return out


def _estimate_legacy(
    redacted: str,
    *,
    profile: Profile,
    clarification: ClarificationPolicy,
    deps: EstimatorDeps,
    meta: list[StepMeta],
    t0: float,
) -> EstimateResult:
    cfg = deps.config
    runtime = deps.runtime

    blocks_client = deps.llm_factory("estimate_blocks")
    llm_blocks, bmeta = run_blocks_step(
        redacted,
        derived=profile.derived.model_dump(),
        client=blocks_client,
        cfg=cfg,
    )
    meta.append(bmeta)
    _log_step(bmeta)

    block_plans: list[BlockPlan] = [
        BlockPlan(kind=b["kind"], purpose_ru=b.get("purpose_ru") or "", added_by="llm")
        for b in llm_blocks
    ]

    code_items: list[WorkItem] = []
    for kind, purpose, keys in code_added_blocks(profile, cfg):
        if not any(bp.kind == kind for bp in block_plans):
            block_plans.append(BlockPlan(kind=kind, purpose_ru=purpose, added_by="code"))
        for key in keys:
            if key not in cfg.catalog_by_key:
                continue
            vol = None
            if key == "eval_dataset":
                vol = {"n_examples": [100, 100]}
            code_items.append(
                WorkItem(
                    block_kind=kind,
                    key=key,
                    volume=vol,
                    volume_source="assumed",
                    reasons=[],
                    evidence=None,
                )
            )

    items_client = deps.llm_factory("estimate_items")
    work_items: list[WorkItem] = list(code_items)
    llm_block_list = [b for b in block_plans if b.added_by == "llm"]

    def _one(block: BlockPlan) -> tuple[list[WorkItem], StepMeta]:
        return run_items_step(
            redacted,
            block={"kind": block.kind, "purpose_ru": block.purpose_ru},
            derived=profile.derived.model_dump(),
            client=items_client,
            cfg=cfg,
        )

    if llm_block_list:
        with ThreadPoolExecutor(max_workers=runtime.max_parallel_items) as pool:
            futures = {pool.submit(_one, b): b for b in llm_block_list}
            for fut in as_completed(futures):
                try:
                    its, imeta = fut.result()
                except StepError:
                    raise
                except Exception as exc:
                    raise StepError("provider_unavailable") from exc
                work_items.extend(its)
                meta.append(imeta)
                _log_step(imeta)
                if not its:
                    profile.flags.append("unmatched_block")

    work_items, norm_notes = normalize_work_items(
        work_items,
        interface_final=profile.derived.interface_final,
        latency_tier=profile.derived.latency_tier,
        retrieval_size=profile.derived.retrieval_size,
    )
    if norm_notes:
        profile.flags.append("items_normalized")
        log.info(
            "estimate_items_normalized dropped=%s notes=%s",
            len(norm_notes),
            ",".join(norm_notes[:12]),
        )

    stack = match_stack(
        blocks=[bp.model_dump() for bp in block_plans],
        items=work_items,
        derived=profile.derived,
        facts=profile.facts,
        catalog=cfg.stack,
    )

    has_scans = "scans_images" in (profile.facts.data_formats.value or [])
    catalog_by_key = {k: v.model_dump() for k, v in cfg.catalog_by_key.items()}
    est = score(
        profile.derived.model_dump(),
        [bp.model_dump() for bp in block_plans],
        [w.model_dump() for w in work_items],
        cfg.rates_dict(),
        catalog_by_key,
        assumptions=[a.model_dump() for a in profile.assumptions],
        has_scans=has_scans,
    )

    index = deps.analogs_index
    if index is None:
        root = deps.repo_root or cfg.config_dir.parent
        index_path = Path(cfg.analogs.index_path)
        if not index_path.is_absolute():
            index_path = root / index_path
        index = load_index(index_path)
    tags = build_analog_tags(profile)
    primary = profile.facts.task_types.primary or ""
    family = ""
    if primary and primary in cfg.profile.task_types:
        family = cfg.profile.task_types[primary].family
    analog = lookup(
        index,
        category=primary,
        family=family,
        tags=tags,
        cfg=cfg.analogs.model_dump(),
    )
    est = apply_analog_selfcheck(
        est,
        analog.to_dict(),
        rates=cfg.rates_dict(),
        selfcheck=cfg.analogs.selfcheck,
    )

    questions = sensitivity_questions(
        base_estimate=est,
        profile_derived=profile.derived.model_dump(),
        assumptions=[a.model_dump() for a in profile.assumptions],
        items=[w.model_dump() for w in work_items],
        blocks=[bp.model_dump() for bp in block_plans],
        rates=cfg.rates_dict(),
        catalog_by_key=catalog_by_key,
        questions_cfg=cfg.questions.model_dump(),
        catalog_items=cfg.catalog_dicts(),
    )
    q_out = [
        QuestionOut(
            key=q.key,
            text_ru=q.text_ru,
            default_used=q.default_used,
            impact_pct=q.impact_pct,
            direction=q.direction,
            kind=q.kind,
        )
        for q in questions
    ]
    open_q: list[QuestionOut] = []
    ask_q: list[QuestionOut] = []
    if clarification == "defer_in_kp":
        open_q = q_out
    else:
        ask_q = q_out

    flags = sorted(set(list(profile.flags) + list(est.review_flags)))
    result = EstimateResult(
        status="estimated",
        profile=profile,
        blocks=block_plans,
        stack=stack,
        estimate=est.to_dict(),
        questions=ask_q,
        open_questions=open_q,
        flags=flags,
        clarification_policy=clarification,
        output_format=runtime.output_format,
        pipeline="legacy",
        meta=meta,
    )
    _log_done(result, deps.clock() - t0)
    return result


def _log_step(meta: StepMeta) -> None:
    log.info(
        "estimate_step step=%s model=%s prompt_version=%s tokens=%s latency_ms=%s "
        "dropped_values=%s repair_used=%s",
        meta.step,
        meta.model,
        meta.prompt_version,
        meta.tokens,
        meta.latency_ms,
        meta.dropped_values,
        meta.repair_used,
    )


def _log_done(result: EstimateResult, elapsed: float) -> None:
    est = result.estimate or {}
    total_h = est.get("total_h")
    price = est.get("price")
    weeks = est.get("weeks")
    log.info(
        "estimate_done status=%s pipeline=%s n_units=%s n_blocks=%s total_h=%s price=%s "
        "weeks=%s n_questions=%s flags=%s elapsed_ms=%s",
        result.status,
        result.pipeline,
        len(result.units),
        len(result.blocks),
        total_h,
        price,
        weeks,
        len(result.questions) + len(result.open_questions),
        ",".join(result.flags),
        int(elapsed * 1000),
    )


# re-export for typing convenience
__all__ = ["EstimatorDeps", "estimate", "UnitPlanEntry"]
