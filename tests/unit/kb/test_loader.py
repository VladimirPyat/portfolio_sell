"""kb.loader on the fixture content tree (kb.md §Sources / §Entry model / §Normalisation)."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import pytest

from kb import KbLoadError, KnowledgeBase
from kb.loader import load_content, parse_entry_meta
from tests.chat_support import KB_FIXTURE

LEAD = "/lead.html"


@pytest.fixture(scope="module")
def loaded():  # type: ignore[no-untyped-def]
    return load_content(KB_FIXTURE, LEAD)


def _by_id(loaded):  # type: ignore[no-untyped-def]
    return {e.id: e for e in loaded.entries}


def _copy_fixture(tmp_path: Path) -> Path:
    dst = tmp_path / "content"
    shutil.copytree(KB_FIXTURE, dst)
    return dst


def test_expected_ids_loaded(loaded) -> None:  # type: ignore[no-untyped-def]
    assert set(_by_id(loaded)) == {
        "fx-privacy-chat", "fx-pricing-cost", "fx-pricing-hidden", "fx-process-timeline",
        "fx-process-demo", "fx-obj-expensive", "fx-obj-timeline", "case-demo-bot-1",
        "case-demo-bot-2", "site-about", "site-contacts",
    }


def test_comment_metadata_parsed(loaded) -> None:  # type: ignore[no-untyped-def]
    e = _by_id(loaded)
    assert e["fx-pricing-cost"].case == "demo-bot"
    assert e["fx-pricing-cost"].kind == "faq"
    assert e["fx-pricing-cost"].topic == "pricing"
    assert e["fx-obj-expensive"].kind == "objection"
    assert e["fx-obj-expensive"].related == ("fx-pricing-cost",)
    assert e["fx-process-timeline"].case is None
    assert e["fx-pricing-cost"].question == "Сколько стоит фикстурный помощник?"


def test_parse_entry_meta_lists_and_scalars() -> None:
    meta = parse_entry_meta("id: a-b; tags: [x, y ,z]; case: none; links: []", "f.md")
    assert meta == {"id": "a-b", "tags": ["x", "y", "z"], "case": "none", "links": []}
    with pytest.raises(KbLoadError):
        parse_entry_meta("id a-b", "f.md")


def test_tags_union_file_entry_topic_case(loaded) -> None:  # type: ignore[no-untyped-def]
    tags = set(_by_id(loaded)["fx-pricing-cost"].tags)
    assert {"pricing", "cost", "estimate", "budget", "demo-bot"} <= tags
    assert len(_by_id(loaded)["fx-pricing-cost"].tags) == len(tags)  # unique


def test_site_flag_file_default_and_entry_override(loaded) -> None:  # type: ignore[no-untyped-def]
    e = _by_id(loaded)
    assert e["fx-pricing-cost"].site is True  # FAQ file default
    assert e["fx-pricing-hidden"].site is False  # entry override
    assert e["fx-process-timeline"].site is False  # file-level site: false
    assert e["fx-process-demo"].site is True  # entry override of file false
    assert e["fx-obj-expensive"].site is False  # objection default
    # KB keeps entries regardless of `site`
    assert "fx-pricing-hidden" in e and "fx-process-timeline" in e


def test_todo_stripped_and_todo_only_excluded(loaded) -> None:  # type: ignore[no-untyped-def]
    e = _by_id(loaded)
    assert "fx-pricing-todo" not in e
    assert loaded.excluded == 1
    cost = e["fx-pricing-cost"].answer
    assert "TODO" not in cost and "вилку цен" not in cost
    assert "30 тысяч" in cost
    for entry in loaded.entries:
        assert "TODO(owner)" not in entry.answer
        assert "<!--" not in entry.answer


def test_lead_form_alias_mapped(loaded) -> None:  # type: ignore[no-untyped-def]
    cost = _by_id(loaded)["fx-pricing-cost"]
    assert LEAD in cost.links
    assert "#lead-form" not in " ".join(cost.links)
    assert f"]({LEAD})" in cost.answer
    assert "#lead-form" not in cost.answer


def test_alias_target_follows_config() -> None:
    loaded = load_content(KB_FIXTURE, "/zayavka.html")
    cost = {e.id: e for e in loaded.entries}["fx-pricing-cost"]
    assert "/zayavka.html" in cost.links and "](/zayavka.html)" in cost.answer


def test_bad_links_dropped_with_warning_without_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    loaded = load_content(KB_FIXTURE, LEAD)
    hidden = {e.id: e for e in loaded.entries}["fx-pricing-hidden"]
    assert hidden.links == (LEAD,)
    contacts = {e.id: e for e in loaded.entries}["site-contacts"]
    assert all(not link.startswith("mailto:") for link in contacts.links)
    assert "https://t.me/example_owner" in contacts.links
    assert loaded.warnings == 3  # javascript:, //evil, mailto:
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "javascript" not in text and "evil.example" not in text and "owner@" not in text


def test_case_sections_with_tech_public_and_nda(loaded) -> None:  # type: ignore[no-untyped-def]
    e = _by_id(loaded)
    first = e["case-demo-bot-1"]
    assert first.kind == "case" and first.case == "demo-bot"
    assert first.question == "Задача бизнеса"
    assert e["case-demo-bot-2"].question == "Решение"
    assert {"/cases/demo-bot.html", "https://demo.example.org/",
            "https://github.com/example/demo-bot"} <= set(first.links)
    assert {"catalog", "chat", "demo-bot"} <= set(first.tags)
    assert first.nda is True
    info = loaded.cases["demo-bot"]
    assert info.tech_public == ("https://github.com/example/demo-bot",)
    assert info.nda is True
    assert info.title == "Фикстурный демо-бот"


def test_site_entries_loaded(loaded) -> None:  # type: ignore[no-untyped-def]
    e = _by_id(loaded)
    assert e["site-about"].kind == "site"
    assert "https://habr.com/ru/users/example/" in e["site-about"].links


def test_excluded_sources_not_loaded(loaded) -> None:  # type: ignore[no-untyped-def]
    sources = {e.source_file for e in loaded.entries}
    for name in ("faq/overview.md", "site/policy_placeholder.md", "site/consent_placeholder.md",
                 "site/widget.md", "site/lead_form.md", "site/assistant.md"):
        assert name not in sources
    blob = "\n".join(e.answer + e.question for e in loaded.entries)
    for marker in ("FIXTURE_POLICY_MARKER", "FIXTURE_CONSENT_MARKER", "FIXTURE_WIDGET_MARKER",
                   "FIXTURE_LEADFORM_MARKER", "Фикстура: я отвечаю"):
        assert marker not in blob


def test_site_map_from_assistant_md(loaded) -> None:  # type: ignore[no-untyped-def]
    paths = [link.path for link in loaded.site_map]
    for p in ("/", "/cases/", "/faq.html", "/about.html", "/lead.html", "/policy.html",
              "/consent.html"):
        assert p in paths


def test_duplicate_id_fails(tmp_path: Path) -> None:
    content = _copy_fixture(tmp_path)
    extra = content / "faq" / "zz_dup.md"
    extra.write_text(
        "---\ntopic: dup\n---\n\n## Дубль?\n\n<!-- id: fx-pricing-cost; tags: [x] -->\n\n"
        "Повторяющийся идентификатор должен остановить загрузку базы.\n",
        encoding="utf-8",
    )
    with pytest.raises(KbLoadError, match="fx-pricing-cost"):
        load_content(content, LEAD)


def test_entry_without_metadata_fails(tmp_path: Path) -> None:
    content = _copy_fixture(tmp_path)
    (content / "faq" / "zz_bad.md").write_text(
        "---\ntopic: bad\n---\n\n## Без метаданных\n\nТекст ответа без комментария id.\n",
        encoding="utf-8",
    )
    with pytest.raises(KbLoadError, match="zz_bad.md"):
        load_content(content, LEAD)


def test_bad_front_matter_fails(tmp_path: Path) -> None:
    content = _copy_fixture(tmp_path)
    (content / "faq" / "zz_front.md").write_text("---\ntopic: [unclosed\n---\n", encoding="utf-8")
    with pytest.raises(KbLoadError, match="zz_front.md"):
        load_content(content, LEAD)


def test_missing_dir_and_empty_kb_fail(tmp_path: Path) -> None:
    with pytest.raises(KbLoadError):
        load_content(tmp_path / "nope", LEAD)
    (tmp_path / "empty" / "faq").mkdir(parents=True)
    with pytest.raises(KbLoadError, match="empty"):
        load_content(tmp_path / "empty", LEAD)


def test_report_counts_only() -> None:
    kb = KnowledgeBase.load(KB_FIXTURE, LEAD)
    report = kb.report()
    assert report["faq"] == 5 and report["objection"] == 2
    assert report["case"] == 2 and report["site"] == 2
    assert report["excluded"] == 1 and report["warnings"] == 3
    assert report["vocabulary"] == len(kb.vocabulary()) > 0
    assert all(isinstance(v, int) for v in report.values())


def test_vocabulary_has_tags_topics_and_case_slugs() -> None:
    vocab = KnowledgeBase.load(KB_FIXTURE, LEAD).vocabulary()
    assert list(vocab) == sorted(set(vocab))
    for tag in ("pricing", "process", "data_privacy", "timeline", "policy", "demo-bot",
                "competitors", "cases", "site"):
        assert tag in vocab
