"""[S2a-NORM] Decomposition hygiene rules."""

from __future__ import annotations

from estimator.normalize_items import normalize_work_items
from estimator.schemas import WorkItem


def _w(kind: str, key: str) -> WorkItem:
    return WorkItem(
        block_kind=kind,
        key=key,
        volume=None,
        volume_source="stated",
        reasons=[],
        evidence=None,
    )


def test_logic_keeps_highest_only() -> None:
    items = [
        _w("agent_logic", "linear"),
        _w("agent_logic", "multi_agent"),
        _w("agent_logic", "dialog_memory"),
        _w("agent_logic", "tool_calling"),
    ]
    out, notes = normalize_work_items(
        items, interface_final="messenger_bot", latency_tier="interactive", retrieval_size="tiny"
    )
    keys = {i.key for i in out}
    assert keys == {"multi_agent", "tool_calling"}
    assert any(n.startswith("logic_drop:") for n in notes)


def test_channel_cap_and_ui_drop() -> None:
    items = [
        _w("input_channel", "telegram_bot"),
        _w("input_channel", "max_bot"),
        _w("input_channel", "vk_bot"),
        _w("input_channel", "whatsapp"),
        _w("ui", "rich_spa"),
        _w("output_channel", "tts_voice"),
        _w("output_channel", "text_reply"),
    ]
    out, notes = normalize_work_items(
        items, interface_final="messenger_bot", latency_tier="interactive", retrieval_size=None
    )
    keys = {i.key for i in out}
    assert "rich_spa" not in keys
    assert "tts_voice" not in keys
    assert "text_reply" in keys
    assert sum(1 for i in out if i.block_kind == "input_channel") <= 2


def test_knowledge_one_size() -> None:
    items = [_w("knowledge", "tiny"), _w("knowledge", "small"), _w("knowledge", "corpus_ingestion")]
    out, _ = normalize_work_items(
        items, interface_final="web_widget", latency_tier="batch", retrieval_size="tiny"
    )
    sizes = {i.key for i in out if i.key in {"tiny", "small", "medium", "large", "very_large"}}
    assert sizes == {"tiny"}


def test_voice_context_keeps_sip_and_tts() -> None:
    items = [
        _w("input_channel", "voice_sip"),
        _w("input_channel", "http_webhook"),
        _w("output_channel", "tts_voice"),
        _w("output_channel", "text_reply"),
        _w("output_channel", "crm_write"),
    ]
    out, notes = normalize_work_items(
        items, interface_final="messenger_bot", latency_tier="interactive", retrieval_size=None
    )
    keys = {i.key for i in out}
    assert "voice_sip" in keys
    assert "tts_voice" in keys
    assert not any(n.startswith("channel_drop:voice_sip") for n in notes)
    assert not any(n.startswith("output_drop:tts_voice") for n in notes)


def test_integration_cap() -> None:
    items = [
        _w("integrations", "custom_api"),
        _w("integrations", "marketplaces"),
        _w("integrations", "telephony"),
        _w("integrations", "email_send"),
        _w("integrations", "telegram_send"),
    ]
    out, notes = normalize_work_items(
        items, interface_final="none_api_batch", latency_tier="batch", retrieval_size=None
    )
    assert len([i for i in out if i.block_kind == "integrations"]) == 3
    assert any(n.startswith("integration_cap:") for n in notes)
