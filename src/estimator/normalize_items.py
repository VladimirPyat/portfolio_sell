"""Post-LLM normalization of work items (decomposition hygiene).

The items step often emits a «kitchen sink»: every agent_logic variant, every
messenger channel, rich_spa without rich UI, both tiny and small knowledge, etc.
These rules keep the highest-signal item per family so hours stay proportional.
"""

from __future__ import annotations

from estimator.schemas import WorkItem

# Prefer the most complex single logic style (one of these).
_LOGIC_RANK = {
    "multi_agent": 4,
    "dialog_memory": 3,
    "branching": 2,
    "linear": 1,
}

_KNOWLEDGE_SIZES = ("very_large", "large", "medium", "small", "tiny")

_VOICE_OUTPUT = frozenset({"tts_voice"})
_VOICE_INPUT = frozenset({"voice_sip", "stt_basic", "stt_diarization"})


def normalize_work_items(
    items: list[WorkItem],
    *,
    interface_final: str | None,
    latency_tier: str | None,
    retrieval_size: str | None,
) -> tuple[list[WorkItem], list[str]]:
    """Return filtered items + notes (flag strings) about what was dropped."""
    notes: list[str] = []
    by_kind: dict[str, list[WorkItem]] = {}
    for it in items:
        by_kind.setdefault(it.block_kind, []).append(it)

    keys = {it.key for it in items}
    # Real voice stack: SIP and/or STT+TTS. Lone tts_voice is often a false positive.
    voice_context = bool(
        "voice_sip" in keys
        or ({"tts_voice"} <= keys and (keys & {"stt_basic", "stt_diarization"}))
        or latency_tier == "realtime_voice"
        or interface_final in {"voice_phone", "voice_ivr"}
    )

    out: list[WorkItem] = []

    for kind, group in by_kind.items():
        if kind == "agent_logic":
            out.extend(_normalize_logic(group, notes))
        elif kind == "input_channel":
            out.extend(
                _normalize_channels(
                    group, interface_final, latency_tier, voice_context, notes
                )
            )
        elif kind == "knowledge":
            out.extend(_normalize_knowledge(group, retrieval_size, notes))
        elif kind == "ui":
            out.extend(_normalize_ui(group, interface_final, notes))
        elif kind == "output_channel":
            out.extend(
                _normalize_output(
                    group, latency_tier, interface_final, voice_context, notes
                )
            )
        elif kind == "understanding":
            out.extend(_normalize_understanding(group, latency_tier, notes))
        elif kind == "integrations":
            out.extend(_normalize_integrations(group, notes))
        else:
            out.extend(_dedupe_keys(group, notes))

    return out, notes


def _dedupe_keys(group: list[WorkItem], notes: list[str]) -> list[WorkItem]:
    seen: set[str] = set()
    kept: list[WorkItem] = []
    for it in group:
        if it.key in seen:
            notes.append(f"dedupe:{it.block_kind}:{it.key}")
            continue
        seen.add(it.key)
        kept.append(it)
    return kept


def _normalize_logic(group: list[WorkItem], notes: list[str]) -> list[WorkItem]:
    group = _dedupe_keys(group, notes)
    ranked = [it for it in group if it.key in _LOGIC_RANK]
    tools = [it for it in group if it.key == "tool_calling"]
    other = [it for it in group if it.key not in _LOGIC_RANK and it.key != "tool_calling"]
    kept: list[WorkItem] = []
    if ranked:
        best = max(ranked, key=lambda it: _LOGIC_RANK[it.key])
        kept.append(best)
        for it in ranked:
            if it.key != best.key:
                notes.append(f"logic_drop:{it.key}->keep_{best.key}")
    kept.extend(tools)
    kept.extend(other)
    return kept


def _normalize_channels(
    group: list[WorkItem],
    interface_final: str | None,
    latency_tier: str | None,
    voice_context: bool,
    notes: list[str],
) -> list[WorkItem]:
    group = _dedupe_keys(group, notes)
    # Cap messenger-like bots: keep at most two.
    messengers = [
        it
        for it in group
        if it.key
        in {
            "telegram_bot",
            "max_bot",
            "vk_bot",
            "whatsapp",
            "email_imap",
            "site_widget",
        }
    ]
    rest = [it for it in group if it not in messengers]
    if len(messengers) > 2:
        prefer = ["site_widget", "telegram_bot", "whatsapp", "max_bot", "vk_bot", "email_imap"]
        messengers_sorted = sorted(
            messengers,
            key=lambda it: prefer.index(it.key) if it.key in prefer else 99,
        )
        drop = messengers_sorted[2:]
        messengers = messengers_sorted[:2]
        for it in drop:
            notes.append(f"channel_cap:{it.key}")

    # Drop stray voice SIP only when the whole estimate is not a voice task.
    if not voice_context:
        kept_rest = []
        for it in rest:
            if it.key == "voice_sip":
                notes.append(f"channel_drop:voice_sip:latency={latency_tier}")
                continue
            kept_rest.append(it)
        rest = kept_rest

    # Batch / API tasks: drop messenger bots unless interface is messenger/widget.
    if interface_final in {None, "none_api_batch", "rich_web_app", "simple_web"}:
        if interface_final != "simple_web":
            for it in list(messengers):
                if it.key in {"telegram_bot", "max_bot", "vk_bot", "whatsapp"}:
                    notes.append(f"channel_drop:{it.key}:interface={interface_final}")
                    messengers.remove(it)

    # Cap total input channels at 3 (http + up to 2 others).
    combined = rest + messengers
    if len(combined) > 3:
        prefer_order = [
            "http_webhook",
            "voice_sip",
            "site_widget",
            "telegram_bot",
            "whatsapp",
            "email_imap",
            "site_parsing",
            "max_bot",
            "vk_bot",
        ]
        combined_sorted = sorted(
            combined,
            key=lambda it: prefer_order.index(it.key) if it.key in prefer_order else 99,
        )
        for it in combined_sorted[3:]:
            notes.append(f"channel_cap_total:{it.key}")
        combined = combined_sorted[:3]
    return combined


def _normalize_knowledge(
    group: list[WorkItem],
    retrieval_size: str | None,
    notes: list[str],
) -> list[WorkItem]:
    group = _dedupe_keys(group, notes)
    sizes = [it for it in group if it.key in _KNOWLEDGE_SIZES]
    rest = [it for it in group if it.key not in _KNOWLEDGE_SIZES]
    if not sizes:
        return rest
    # Prefer profile retrieval_size when present among chosen sizes.
    if retrieval_size and any(it.key == retrieval_size for it in sizes):
        keep = next(it for it in sizes if it.key == retrieval_size)
    else:
        # largest claimed wins (conservative for pricing) — actually prefer smallest
        # that was listed to avoid RAG inflation: pick tiny < small < ...
        order = {k: i for i, k in enumerate(_KNOWLEDGE_SIZES)}
        keep = min(sizes, key=lambda it: order.get(it.key, 99))
    for it in sizes:
        if it.key != keep.key:
            notes.append(f"knowledge_drop:{it.key}->keep_{keep.key}")
    return [keep, *rest]


def _normalize_ui(
    group: list[WorkItem],
    interface_final: str | None,
    notes: list[str],
) -> list[WorkItem]:
    group = _dedupe_keys(group, notes)
    if interface_final in (None, "none_api_batch", "messenger_bot", "web_widget"):
        dropped = [it for it in group if it.key in {"rich_spa", "web_app_roles", "dashboard"}]
        kept = [it for it in group if it not in dropped]
        for it in dropped:
            notes.append(f"ui_drop:{it.key}:interface={interface_final}")
        return kept
    if interface_final == "simple_web":
        dropped = [it for it in group if it.key in {"rich_spa", "web_app_roles", "dashboard"}]
        kept = [it for it in group if it not in dropped]
        if not any(it.key == "simple_admin" for it in kept) and dropped:
            # leave empty — simple_web often needs no separate UI item
            pass
        for it in dropped:
            notes.append(f"ui_drop:{it.key}:interface=simple_web")
        return kept
    # rich_web_app: at most one of rich_spa / web_app_roles / dashboard
    rich = [it for it in group if it.key in {"rich_spa", "web_app_roles", "dashboard"}]
    rest = [it for it in group if it not in rich]
    if len(rich) > 1:
        prefer = {"rich_spa": 0, "web_app_roles": 1, "dashboard": 2}
        rich_sorted = sorted(rich, key=lambda it: prefer.get(it.key, 9))
        for it in rich_sorted[1:]:
            notes.append(f"ui_drop:{it.key}->keep_{rich_sorted[0].key}")
        rich = rich_sorted[:1]
    return rest + rich


def _normalize_output(
    group: list[WorkItem],
    latency_tier: str | None,
    interface_final: str | None,
    voice_context: bool,
    notes: list[str],
) -> list[WorkItem]:
    group = _dedupe_keys(group, notes)
    # Drop TTS only when it looks like a false positive (no voice stack elsewhere).
    if not voice_context:
        dropped = [it for it in group if it.key in _VOICE_OUTPUT]
        kept = [it for it in group if it not in dropped]
        for it in dropped:
            notes.append(f"output_drop:{it.key}:latency={latency_tier}")
        group = kept

    # Kitchen-sink outputs: keep at most two (prefer text_reply / tts / crm).
    if len(group) > 2:
        prefer = ["tts_voice", "text_reply", "crm_write", "email_send", "document_pdf_excel"]
        ranked = sorted(
            group,
            key=lambda it: prefer.index(it.key) if it.key in prefer else 99,
        )
        for it in ranked[2:]:
            notes.append(f"output_cap:{it.key}")
        group = ranked[:2]

    # Messenger / API without document UX: drop PDF/Excel unless rich web.
    if interface_final in {"messenger_bot", "web_widget", "none_api_batch"}:
        kept = []
        for it in group:
            if it.key == "document_pdf_excel":
                notes.append(f"output_drop:document_pdf_excel:interface={interface_final}")
                continue
            kept.append(it)
        group = kept
    return group


def _normalize_integrations(group: list[WorkItem], notes: list[str]) -> list[WorkItem]:
    group = _dedupe_keys(group, notes)
    if len(group) <= 3:
        return group
    prefer = [
        "amocrm",
        "bitrix24",
        "1c",
        "sheets",
        "excel",
        "custom_api",
        "telegram_send",
        "email_send",
        "google_calendar",
        "telephony",
        "marketplaces",
    ]
    ranked = sorted(
        group,
        key=lambda it: prefer.index(it.key) if it.key in prefer else 99,
    )
    for it in ranked[3:]:
        notes.append(f"integration_cap:{it.key}")
    return ranked[:3]


def _normalize_understanding(
    group: list[WorkItem],
    latency_tier: str | None,
    notes: list[str],
) -> list[WorkItem]:
    group = _dedupe_keys(group, notes)
    # Drop STT when not a voice/audio latency tier and no voice channel context —
    # still allow if only understanding is STT (speech_to_text tasks).
    # Milder rule: if both stt_basic and stt_diarization, keep diarization only.
    stt = [it for it in group if it.key in _VOICE_INPUT and it.key.startswith("stt_")]
    if len(stt) > 1:
        keep = next((it for it in stt if it.key == "stt_diarization"), stt[0])
        for it in stt:
            if it.key != keep.key:
                notes.append(f"stt_drop:{it.key}->keep_{keep.key}")
        group = [it for it in group if it not in stt or it.key == keep.key]
    return group
