"""kb.retrieve on the fixture KB: scoring, boosts, related, caps, allow-list (kb.md §Retrieval)."""

from __future__ import annotations

from kb import KnowledgeBase, RetrieveLimits
from kb.retrieve import score_entry
from kb.schemas import Entry
from kb.vocab import stems
from tests.chat_support import KB_FIXTURE

LEAD = "/lead.html"


def _kb(max_entries: int = 6, max_related: int = 4, max_context_chars: int = 8000):  # type: ignore[no-untyped-def]
    return KnowledgeBase.load(
        KB_FIXTURE, LEAD,
        limits=RetrieveLimits(max_entries=max_entries, max_related=max_related,
                              max_context_chars=max_context_chars),
    )


def _entry(**kw: object) -> Entry:
    base: dict[str, object] = dict(
        id="x", source_file="f.md", kind="faq", topic="pricing", site=True,
        tags=("pricing", "cost"), case=None, related=(), links=(), question="q", answer="a",
    )
    base.update(kw)
    return Entry(**base)  # type: ignore[arg-type]


def test_score_formula() -> None:
    e = _entry(case="demo-bot", tags=("pricing", "cost", "demo-bot"))
    # 3*|{cost, pricing}| + 3*case + 2*topic + 1*keywords(стоим)
    s = score_entry(e, frozenset({"стоим"}), frozenset({"стоим", "сроки"}),
                    frozenset({"cost", "pricing"}), "demo-bot", None)
    assert s == 3 * 2 + 3 + 2 + 1
    assert score_entry(e, frozenset(), frozenset(), frozenset(), None, "faq") == 0
    assert score_entry(e, frozenset(), frozenset(), frozenset({"cost"}), None, "faq") == 4
    obj = _entry(kind="objection")
    assert score_entry(obj, frozenset(), frozenset(), frozenset({"cost"}), None,
                       "objection") == 5
    assert score_entry(obj, frozenset(), frozenset(), frozenset({"cost"}), None, "faq") == 3


def test_stems_prefix_and_stop_words() -> None:
    assert stems("Сколько СТОИТ помощник") == frozenset({"сколь", "стоит", "помощ"})
    assert stems("что это где как") == frozenset()
    assert stems("ёлка") == stems("елка")


def test_scoring_order_tag_hit_first() -> None:
    r = _kb().retrieve("", ["budget"], None, "faq")
    assert r.ids[0] == "fx-pricing-cost"


def test_case_match() -> None:
    r = _kb().retrieve("", [], "demo-bot", "faq")
    assert {"case-demo-bot-1", "case-demo-bot-2", "fx-pricing-cost", "fx-process-demo"} <= set(
        r.ids)
    assert "fx-privacy-chat" not in r.ids


def test_objection_boost_changes_order() -> None:
    kb = _kb()
    faq_first = kb.retrieve("", ["competitors", "budget"], None, "faq").ids
    assert faq_first[0] == "fx-pricing-cost"  # 3 + faq boost 1 > 3
    obj_first = kb.retrieve("", ["competitors", "budget"], None, "objection").ids
    assert obj_first[0] == "fx-obj-expensive"  # 3 + objection boost 2 > 3


def test_related_expansion_objection_points_at_selected() -> None:
    r = _kb(max_entries=1).retrieve("", ["budget"], None, "faq")
    assert r.ids[0] == "fx-pricing-cost"
    assert "fx-obj-expensive" in r.ids  # objection whose `related` contains the selected id


def test_related_expansion_from_selected_objection() -> None:
    r = _kb(max_entries=1).retrieve("", ["urgent"], None, "objection")
    assert r.ids[0] == "fx-obj-timeline"
    assert "fx-process-timeline" in r.ids  # `related` of the selected objection


def test_max_entries_and_max_related_caps() -> None:
    wide = _kb(max_entries=2, max_related=4).retrieve("", ["budget", "timeline"], None, None)
    assert wide.ids[:2] == ("fx-pricing-cost", "fx-process-timeline")
    assert {"fx-obj-expensive", "fx-obj-timeline"} <= set(wide.ids)
    narrow = _kb(max_entries=2, max_related=1).retrieve("", ["budget", "timeline"], None, None)
    assert len(narrow.ids) == 3
    assert narrow.ids[:2] == ("fx-pricing-cost", "fx-process-timeline")


def test_max_context_chars_drops_lowest_first() -> None:
    full = _kb().retrieve("", [], "demo-bot", "faq")
    assert len(full.ids) >= 3
    cap = len(full.context_text) // 2
    capped = _kb(max_context_chars=cap).retrieve("", [], "demo-bot", "faq")
    assert len(capped.context_text) <= cap
    assert 1 <= len(capped.ids) < len(full.ids)
    assert capped.ids == full.ids[: len(capped.ids)]
    tiny = _kb(max_context_chars=40).retrieve("", [], "demo-bot", "faq")
    assert len(tiny.ids) == 1 and len(tiny.context_text) <= 40


def test_context_format() -> None:
    r = _kb().retrieve("", ["budget"], None, "faq")
    assert r.context_text.startswith("[fx-pricing-cost] Q: ")
    assert "\nA: " in r.context_text and "Links: " in r.context_text
    case = _kb().retrieve("", [], "demo-bot", "faq").context_text
    assert "Фикстурный демо-бот — Задача бизнеса" in case


def test_empty_result() -> None:
    r = _kb().retrieve("квантовая хромодинамика", [], None, "faq")
    assert r.empty and r.ids == () and r.links == () and r.context_text == ""
    assert _kb().retrieve("что это где", [], None, None).empty


def test_keyword_only_hit() -> None:
    r = _kb().retrieve("Какие сроки проекта?", [], None, None)
    assert "fx-process-timeline" in r.ids


def test_links_allow_list_includes_site_map_and_entry_links() -> None:
    kb = _kb()
    r = kb.retrieve("", ["budget"], None, "faq")
    for link in kb.site_map:
        assert link.path in r.links
    assert "/cases/demo-bot.html" in r.links and LEAD in r.links
    assert len(r.links) == len(set(r.links))
