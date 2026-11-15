"""LLM steps 1 / 3 / 4: profile, blocks, items — with validation and one repair."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from estimator.config import EstimatorConfig
from estimator.schemas import (
    BlocksLlmOut,
    ClientLanguageFact,
    ClientTechFact,
    Fact,
    ItemsLlmOut,
    ProfileFacts,
    ProfileLlmOut,
    StepMeta,
    TaskTypesFact,
    WorkItem,
)
from llm.client import ChatModel, LlmResponse, LlmUnavailable

REPAIR_MESSAGE = "Return only valid JSON matching the schema. No markdown fences."
_FENCE = re.compile(r"\A```[a-zA-Z]*\s*\n?(.*?)\n?```\s*\Z", re.S)
M = TypeVar("M", bound=BaseModel)


class StepError(Exception):
    """Mapped to provider_unavailable by the pipeline."""

    def __init__(self, code: str = "provider_unavailable") -> None:
        super().__init__(code)
        self.code = code


def parse_json_model(model: type[M], text: str) -> M | None:
    raw = text.strip()
    fenced = _FENCE.match(raw)
    if fenced:
        raw = fenced.group(1).strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    try:
        return model.model_validate(data)
    except ValidationError:
        return None


def _call_json(
    client: ChatModel,
    messages: list[dict[str, str]],
    *,
    prompt_vars: Mapping[str, str],
    model_cls: type[M],
) -> tuple[M, LlmResponse, bool, int]:
    """One call + optional repair. Returns (parsed, response, repair_used, dropped)."""
    try:
        resp = client.chat_messages(messages, json_mode=True, prompt_vars=prompt_vars)
    except LlmUnavailable as exc:
        raise StepError("provider_unavailable") from exc
    parsed = parse_json_model(model_cls, resp.text)
    repair_used = False
    if parsed is None:
        repair_used = True
        try:
            resp = client.chat_messages(
                messages + [
                    {"role": "assistant", "content": resp.text},
                    {"role": "user", "content": REPAIR_MESSAGE},
                ],
                json_mode=True,
                prompt_vars=prompt_vars,
            )
        except LlmUnavailable as exc:
            raise StepError("provider_unavailable") from exc
        parsed = parse_json_model(model_cls, resp.text)
        if parsed is None:
            raise StepError("provider_unavailable")
    return parsed, resp, repair_used, 0


def _meta(step: str, resp: LlmResponse, *, repair_used: bool, dropped: int) -> StepMeta:
    tokens = resp.total_tokens
    return StepMeta(
        step=step,
        model=resp.model,
        prompt_version=resp.prompt_version,
        tokens=tokens,
        latency_ms=resp.latency_ms,
        dropped_values=dropped,
        repair_used=repair_used,
    )


def _fact(
    raw: dict[str, Any] | None,
    *,
    vocab: Sequence[str] | None = None,
    scalar_str: bool = False,
) -> tuple[Fact[Any], int]:
    dropped = 0
    if not raw:
        return Fact(), 0
    value = raw.get("value")
    conf = raw.get("confidence") or "unknown"
    if conf not in ("stated", "inferred", "unknown"):
        conf = "unknown"
        dropped += 1
    evidence = raw.get("evidence")
    if isinstance(evidence, str) and len(evidence) > 200:
        evidence = evidence[:200]
    # LLM sometimes returns a list for scalar string fields (e.g. content_languages).
    if scalar_str and isinstance(value, list):
        dropped += max(0, len(value) - 1)
        value = value[0] if value else None
    # LLM sometimes returns a bare string for list fields (e.g. load_signals).
    if (
        not scalar_str
        and isinstance(value, str)
        and vocab is not None
        and value in vocab
    ):
        value = [value]
    if vocab is not None and value is not None and value not in vocab and value != "unknown":
        if isinstance(value, list):
            kept = [v for v in value if v in vocab]
            dropped += len(value) - len(kept)
            value = kept
        else:
            dropped += 1
            value = None
            conf = "unknown"
    return Fact(value=value, confidence=conf, evidence=evidence), dropped  # type: ignore[arg-type]


def normalize_profile_facts(
    raw: ProfileLlmOut, cfg: EstimatorConfig
) -> tuple[ProfileFacts, int]:
    voc = cfg.profile.vocabularies
    dropped = 0

    def one(name: str, field: str) -> Fact[Any]:
        nonlocal dropped
        f, d = _fact(getattr(raw, field), vocab=voc.get(name), scalar_str=True)
        dropped += d
        return f

    ai_scope, d = _fact(raw.ai_scope, vocab=voc.get("ai_scope"), scalar_str=True)
    dropped += d
    oos, d = _fact(
        raw.out_of_scope_reason, vocab=voc.get("out_of_scope_reason"), scalar_str=True
    )
    dropped += d
    simpler, d = _fact(raw.simpler_possible, scalar_str=True)
    dropped += d

    tt_raw = raw.task_types or {}
    primary = tt_raw.get("primary")
    secondary = list(tt_raw.get("secondary") or [])
    tt_dropped = 0
    allowed_tt = set(cfg.profile.task_types)
    if primary is not None and primary not in allowed_tt:
        primary = None
        tt_dropped += 1
    kept_sec = [s for s in secondary if s in allowed_tt]
    tt_dropped += len(secondary) - len(kept_sec)
    conf = tt_raw.get("confidence") or "unknown"
    if conf not in ("stated", "inferred", "unknown"):
        conf = "unknown"
        tt_dropped += 1
    tt_ev = tt_raw.get("evidence") or None
    if isinstance(tt_ev, str) and len(tt_ev) > 200:
        tt_ev = tt_ev[:200]
    task_types = TaskTypesFact(
        primary=primary,
        secondary=kept_sec,
        confidence=conf,  # type: ignore[arg-type]
        evidence=tt_ev,
    )
    dropped += tt_dropped

    data_formats, d = _fact(raw.data_formats, vocab=voc.get("data_formats"))
    if data_formats.value is None:
        data_formats = Fact(
            value=[],
            confidence=data_formats.confidence,
            evidence=data_formats.evidence,
        )
    dropped += d
    pd_signals, d = _fact(raw.pd_signals, vocab=voc.get("pd_signals"))
    if pd_signals.value is None:
        pd_signals = Fact(value=[], confidence=pd_signals.confidence, evidence=pd_signals.evidence)
    dropped += d
    load_signals, d = _fact(raw.load_signals, vocab=voc.get("load_signals"))
    if load_signals.value is None:
        load_signals = Fact(
            value=[],
            confidence=load_signals.confidence,
            evidence=load_signals.evidence,
        )
    dropped += d
    rich_ui, d = _fact(raw.rich_ui_signals, vocab=voc.get("rich_ui_signals"))
    if rich_ui.value is None:
        rich_ui = Fact(value=[], confidence=rich_ui.confidence, evidence=rich_ui.evidence)
    dropped += d
    acc, d = _fact(raw.accuracy_signals, vocab=voc.get("accuracy_signals"))
    if acc.value is None:
        acc = Fact(value=[], confidence=acc.confidence, evidence=acc.evidence)
    dropped += d
    lat, d = _fact(raw.latency_signals, vocab=voc.get("latency_signals"))
    if lat.value is None:
        lat = Fact(value=[], confidence=lat.confidence, evidence=lat.evidence)
    dropped += d
    integ, d = _fact(raw.integrations, vocab=voc.get("integrations"))
    if integ.value is None:
        integ = Fact(value=[], confidence=integ.confidence, evidence=integ.evidence)
    dropped += d

    gate_signal, d = _fact(raw.gate_signal, scalar_str=True)
    dropped += d
    modality, d = _fact(raw.modality, vocab=voc.get("modality"), scalar_str=True)
    dropped += d
    mode, d = _fact(raw.mode, vocab=voc.get("mode"), scalar_str=True)
    dropped += d
    project_type_f, d = _fact(
        raw.project_type, vocab=voc.get("project_type"), scalar_str=True
    )
    dropped += d
    classification_reason, d = _fact(raw.classification_reason, scalar_str=True)
    dropped += d
    channels, d = _fact(raw.channels)
    if channels.value is None:
        channels = Fact(value=[], confidence=channels.confidence, evidence=channels.evidence)
    dropped += d
    integration_kind, d = _fact(
        raw.integration_kind, vocab=voc.get("integration_kind"), scalar_str=True
    )
    dropped += d
    tt_tags_raw = raw.type_tags or {}
    tags_val = tt_tags_raw.get("value") if isinstance(tt_tags_raw, dict) else None
    if not isinstance(tags_val, dict):
        tags_val = {}
    tags_conf = (
        tt_tags_raw.get("confidence") if isinstance(tt_tags_raw, dict) else None
    ) or "unknown"
    if tags_conf not in ("stated", "inferred", "unknown"):
        tags_conf = "unknown"
        dropped += 1
    tt_tags_ev = tt_tags_raw.get("evidence") if isinstance(tt_tags_raw, dict) else None
    if isinstance(tt_tags_ev, str) and len(tt_tags_ev) > 200:
        tt_tags_ev = tt_tags_ev[:200]
    type_tags = Fact(
        value=tags_val,
        confidence=tags_conf,  # type: ignore[arg-type]
        evidence=tt_tags_ev,
    )

    # client_tech
    ct_raw = raw.client_tech or {}
    ct_vals_raw = ct_raw.get("value") or []
    ct_kept: list[ClientTechFact] = []
    for item in ct_vals_raw:
        if not isinstance(item, dict):
            dropped += 1
            continue
        kind = item.get("kind")
        if kind not in ("library", "service", "language", "pattern"):
            dropped += 1
            continue
        ct_kept.append(ClientTechFact(name=str(item.get("name") or ""), kind=kind))
    ct_conf = ct_raw.get("confidence") or "unknown"
    if ct_conf not in ("stated", "inferred", "unknown"):
        ct_conf = "unknown"
        dropped += 1
    ct_ev = ct_raw.get("evidence")
    if isinstance(ct_ev, str) and len(ct_ev) > 200:
        ct_ev = ct_ev[:200]
    client_tech = Fact(value=ct_kept, confidence=ct_conf, evidence=ct_ev)  # type: ignore[arg-type]

    cl_raw = raw.client_language or {}
    lang = cl_raw.get("value")
    lang_vocab = voc.get("client_language") or []
    if lang is not None and lang not in lang_vocab:
        lang = None
        dropped += 1
    cl_conf = cl_raw.get("confidence") or "unknown"
    if cl_conf not in ("stated", "inferred", "unknown"):
        cl_conf = "unknown"
        dropped += 1
    cl_ev = cl_raw.get("evidence")
    if isinstance(cl_ev, str) and len(cl_ev) > 200:
        cl_ev = cl_ev[:200]
    client_language = ClientLanguageFact(
        value=lang,
        required=bool(cl_raw.get("required") or False),
        confidence=cl_conf,  # type: ignore[arg-type]
        evidence=cl_ev,
    )

    return (
        ProfileFacts(
            ai_scope=ai_scope,
            out_of_scope_reason=oos,
            simpler_possible=simpler,
            gate_signal=gate_signal,
            modality=modality,
            mode=mode,
            project_type=project_type_f,
            classification_reason=classification_reason,
            channels=channels,
            type_tags=type_tags,
            integration_kind=integration_kind,
            task_types=task_types,
            functions_count=one("functions_count", "functions_count"),
            rules_clarity=one("rules_clarity", "rules_clarity"),
            custom_training=one("custom_training", "custom_training"),
            corpus_size=one("corpus_size", "corpus_size"),
            corpus_updates=one("corpus_updates", "corpus_updates"),
            data_formats=data_formats,
            labeled_data=one("labeled_data", "labeled_data"),
            pd_signals=pd_signals,
            load_signals=load_signals,
            users_per_day=_fact(raw.users_per_day)[0],
            requests_per_day=_fact(raw.requests_per_day)[0],
            fps_required=_fact(raw.fps_required)[0],
            deploy_explicit=one("deploy_explicit", "deploy_explicit"),
            interface=_fact(raw.interface, vocab=voc.get("interface"), scalar_str=True)[0],
            rich_ui_signals=rich_ui,
            accuracy_signals=acc,
            latency_signals=lat,
            integrations=integ,
            client_tech=client_tech,
            client_language=client_language,
            content_languages=_fact(
                raw.content_languages,
                vocab=voc.get("content_languages"),
                scalar_str=True,
            )[0],
        ),
        dropped,
    )


def run_profile_step(
    tz_text: str,
    *,
    client: ChatModel,
    cfg: EstimatorConfig,
    votes: int = 1,
) -> tuple[ProfileFacts, StepMeta]:
    prompt_vars = {
        "task_types": json.dumps(
            {k: v.model_dump() for k, v in cfg.profile.task_types.items()},
            ensure_ascii=False,
        ),
        "facts_schema": json.dumps(cfg.profile.vocabularies, ensure_ascii=False),
    }
    messages = [{"role": "user", "content": f"<tz>\n{tz_text}\n</tz>"}]

    def once() -> tuple[ProfileFacts, LlmResponse, bool, int]:
        parsed, resp, repair, _ = _call_json(
            client, messages, prompt_vars=prompt_vars, model_cls=ProfileLlmOut
        )
        facts, dropped = normalize_profile_facts(parsed, cfg)
        return facts, resp, repair, dropped

    if votes <= 1:
        facts, resp, repair, dropped = once()
        return facts, _meta("profile", resp, repair_used=repair, dropped=dropped)

    runs: list[ProfileFacts] = []
    last_resp: LlmResponse | None = None
    repair_any = False
    dropped_sum = 0
    for _ in range(3):
        facts, resp, repair, dropped = once()
        runs.append(facts)
        last_resp = resp
        repair_any = repair_any or repair
        dropped_sum += dropped
    assert last_resp is not None
    merged = _majority_facts(runs)
    return merged, _meta("profile", last_resp, repair_used=repair_any, dropped=dropped_sum)


def _majority_facts(runs: Sequence[ProfileFacts]) -> ProfileFacts:
    """Majority per top-level fact value; ties → first run."""
    base = runs[0].model_dump()
    for field in base:
        if field in ("task_types", "client_language", "client_tech"):
            continue
        values = []
        for r in runs:
            data = r.model_dump()[field]
            values.append(json.dumps(data.get("value"), ensure_ascii=False, sort_keys=True))
        winner = Counter(values).most_common(1)[0][0]
        for r in runs:
            data = r.model_dump()[field]
            if json.dumps(data.get("value"), ensure_ascii=False, sort_keys=True) == winner:
                base[field] = data
                break
    # primary task type majority
    primaries = [r.task_types.primary for r in runs]
    primary = Counter(primaries).most_common(1)[0][0]
    for r in runs:
        if r.task_types.primary == primary:
            base["task_types"] = r.task_types.model_dump()
            break
    return ProfileFacts.model_validate(base)


def run_blocks_step(
    tz_text: str,
    *,
    derived: Mapping[str, Any],
    client: ChatModel,
    cfg: EstimatorConfig,
) -> tuple[list[dict[str, str]], StepMeta]:
    kinds = {
        k: v.model_dump() for k, v in cfg.blocks.llm_kinds.items()
    }
    prompt_vars = {
        "block_kinds": json.dumps(kinds, ensure_ascii=False),
        "profile_derived": json.dumps(dict(derived), ensure_ascii=False),
    }
    messages = [{"role": "user", "content": f"<tz>\n{tz_text}\n</tz>"}]
    parsed, resp, repair, _ = _call_json(
        client, messages, prompt_vars=prompt_vars, model_cls=BlocksLlmOut
    )
    allowed = set(cfg.blocks.llm_kinds)
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    dropped = 0
    for b in parsed.blocks:
        kind = str(b.get("kind") or "")
        if kind not in allowed:
            dropped += 1
            continue
        if kind in seen:
            continue
        seen.add(kind)
        purpose = str(b.get("purpose_ru") or "")[:150]
        out.append({"kind": kind, "purpose_ru": purpose})
    return out, _meta("blocks", resp, repair_used=repair, dropped=dropped)


def run_items_step(
    tz_text: str,
    *,
    block: Mapping[str, str],
    derived: Mapping[str, Any],
    client: ChatModel,
    cfg: EstimatorConfig,
) -> tuple[list[WorkItem], StepMeta]:
    kind = block["kind"]
    cat_items = [
        i for i in cfg.catalog.items if i.block_kind == kind and i.added_by == "llm"
    ]
    slice_items = [
        {
            "key": i.key,
            "title_ru": i.title_ru,
            "volume_param": i.volume_param,
            "allowed_reasons": list(i.allowed_reasons),
        }
        for i in cat_items
    ]
    allowed_keys = {i.key for i in cat_items}
    reasons_allowed: set[str] = set()
    for i in cat_items:
        reasons_allowed.update(i.allowed_reasons)
    prompt_vars = {
        "catalog_slice": json.dumps(slice_items, ensure_ascii=False),
        "reasons": json.dumps(sorted(reasons_allowed), ensure_ascii=False),
        "block": json.dumps(dict(block), ensure_ascii=False),
        "profile_derived": json.dumps(dict(derived), ensure_ascii=False),
    }
    messages = [{"role": "user", "content": f"<tz>\n{tz_text}\n</tz>"}]
    parsed, resp, repair, _ = _call_json(
        client, messages, prompt_vars=prompt_vars, model_cls=ItemsLlmOut
    )
    out: list[WorkItem] = []
    dropped = 0
    for raw in parsed.items:
        key = str(raw.get("key") or "")
        if key not in allowed_keys:
            dropped += 1
            continue
        cat = cfg.catalog_by_key[key]
        reasons = [str(r) for r in (raw.get("reasons") or [])]
        kept_reasons = [r for r in reasons if r in cat.allowed_reasons]
        dropped += len(reasons) - len(kept_reasons)
        volume = raw.get("volume")
        vol_out: dict[str, list[int]] | None = None
        if isinstance(volume, dict) and cat.volume_param:
            # keep only ints as [min,max]
            cleaned: dict[str, list[int]] = {}
            for pk, pv in volume.items():
                if isinstance(pv, (list, tuple)) and len(pv) >= 2:
                    try:
                        cleaned[str(pk)] = [int(pv[0]), int(pv[1])]
                    except (TypeError, ValueError):
                        dropped += 1
            vol_out = cleaned or None
        elif volume is not None and cat.volume_param is None:
            # ignore unexpected volume
            pass
        src = raw.get("volume_source")
        if src not in ("stated", "assumed", None):
            src = "assumed"
            dropped += 1
        evidence = raw.get("evidence")
        if isinstance(evidence, str) and len(evidence) > 200:
            evidence = evidence[:200]
        out.append(
            WorkItem(
                block_kind=kind,
                key=key,
                volume=vol_out,
                volume_source=src,  # type: ignore[arg-type]
                reasons=kept_reasons,
                evidence=evidence,
            )
        )
    return out, _meta(f"items:{kind}", resp, repair_used=repair, dropped=dropped)


LlmFactory = Callable[[str], ChatModel]
