"""Map EstimateResult (+ optional slot texts) → KpDocument (code assembly)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from proposal.contacts import load_kp_contacts
from proposal.kp_schema import (
    KpDocument,
    KpProposal,
    KpRisk,
    KpStackRow,
    KpStage,
    KpVariant,
)

if TYPE_CHECKING:
    from estimator.config import EstimatorConfig
    from estimator.schemas import EstimateResult

_TITLE_BY_TYPE = {
    "chat_bot": "чат-бота",
    "documents_pipeline": "документооборота с ИИ",
    "agent": "ИИ-агента",
    "voice_bot": "голосового бота",
    "speech_analytics": "речевой аналитики",
    "image_analysis": "анализа изображений",
    "video_stream": "видеоаналитики",
    "free": "ИИ-решения",
}

_STAGE_DELIVERABLE = {
    "mvp": "рабочий контур по согласованному объёму: основные сценарии и проверка на примерах",
    "demo": "тестовый показ на ваших данных; правки по замечаниям",
    "handover": "деплой, доступы, краткая инструкция по сопровождению",
}

_RUNTIME_EXCLUDED = ["токены LLM", "хостинг", "GPU / железо (если on-prem)"]


def fill_kp_document(
    result: EstimateResult,
    *,
    cfg: EstimatorConfig,
    repo_root: Path,
    risks: Sequence[KpRisk] | None = None,
    slots: Mapping[str, Any] | None = None,
    year: int = 2026,
) -> KpDocument:
    """Build client KpDocument. No hours / R-tables in string fields."""
    if result.status != "estimated" or result.profile is None or not result.estimate:
        raise ValueError("fill_kp_document requires status=estimated with profile+estimate")

    profile = result.profile
    derived = profile.derived
    est = result.estimate
    slots = dict(slots or {})
    mode = "complex_conditions" if derived.kp_mode == "complex_conditions" else "standard"
    if "custom_unit" in result.flags or "research_stub" in result.flags:
        mode = "complex_conditions"

    title = str(slots.get("title_subject") or "").strip()
    if not title:
        title = _TITLE_BY_TYPE.get(derived.project_type, "ИИ-решения")

    inputs = _str_list(slots.get("inputs")) or _default_io(profile, side="in")
    outputs = _str_list(slots.get("outputs")) or _default_io(profile, side="out")
    proposals = [
        KpProposal(topic=str(p.get("topic") or ""), proposal=str(p.get("proposal") or ""))
        for p in (slots.get("proposals") or [])
        if isinstance(p, Mapping)
    ]
    # defaults from assumptions when no LLM proposals
    if not proposals:
        for a in profile.assumptions[:4]:
            proposals.append(
                KpProposal(
                    topic=str(a.field),
                    proposal=f"принимаем: {a.value_used}",
                )
            )

    variants = [
        KpVariant(
            id=str(v.get("id") or "A"),
            summary=str(v.get("summary") or ""),
            note=str(v.get("note") or ""),
            preferred=bool(v.get("preferred")),
        )
        for v in (slots.get("variants") or [])
        if isinstance(v, Mapping)
    ]

    stack_rows = _stack_rows(result)
    stages = [
        KpStage(key="mvp", deliverable=_STAGE_DELIVERABLE["mvp"]),
        KpStage(key="demo", deliverable=_STAGE_DELIVERABLE["demo"]),
        KpStage(key="handover", deliverable=_STAGE_DELIVERABLE["handover"]),
    ]

    arch_q = [
        q.text_ru for q in (result.open_questions or result.questions or [])[:6]
    ]
    materials = list(cfg.types.materials_defaults.get(derived.project_type) or [])

    contacts = load_kp_contacts(repo_root, year=year)
    risk_list = list(risks or [])

    return KpDocument(
        mode=mode,  # type: ignore[arg-type]
        title_subject=title[:160],
        inputs=inputs[:12],
        outputs=outputs[:12],
        proposals=proposals,
        variants=variants,
        work_order=_str_list(slots.get("work_order")),
        extra_checks=_str_list(slots.get("extra_checks")),
        stack=stack_rows,
        stages=stages,
        term_ru=str(est.get("term_ru") or _fallback_term(est)),
        price_ru=str(est.get("price_ru") or _fallback_price(est)),
        price_is_orient_only=(mode == "complex_conditions"),
        optional_after_mvp=["расширенная настройка / пробная эксплуатация — отдельно"],
        runtime_excluded=list(_RUNTIME_EXCLUDED),
        risks=risk_list,
        arch_questions=arch_q,
        materials=materials,
        contacts=contacts,
    )


def _stack_rows(result: EstimateResult) -> list[KpStackRow]:
    rows: list[KpStackRow] = []
    for choice in result.stack:
        opts = choice.options or []
        primary = opts[0].title_ru if opts else (choice.item_key or choice.block_kind)
        alt = opts[1].title_ru if len(opts) > 1 else None
        layer = choice.block_kind
        rows.append(KpStackRow(layer=layer, choice=primary[:160], choice_alt=alt))
    if not rows:
        rows.append(KpStackRow(layer="Решение", choice="по согласованному ТЗ"))
    return rows


def _default_io(profile: Any, *, side: str) -> list[str]:
    derived = profile.derived
    if side == "in":
        ch = list(profile.facts.channels.value or [])
        if ch:
            return [f"вход через {', '.join(ch[:3])}"]
        return [f"входные данные для типа {derived.project_type}"]
    return [f"результат работы ({derived.project_type})"]


def _str_list(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for x in raw:
        s = str(x).strip()
        if s:
            out.append(s[:120] if len(s) > 120 else s)
    return out


def _fallback_term(est: Mapping[str, Any]) -> str:
    weeks = est.get("weeks") or [1, 1]
    return f"{weeks[0]}–{weeks[1]} нед."


def _fallback_price(est: Mapping[str, Any]) -> str:
    price = est.get("price") or [0, 0]
    return f"{int(price[0])}–{int(price[1])} ₽"
