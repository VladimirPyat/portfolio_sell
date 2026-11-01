"""Real `content/` loads into the KB and routes privacy questions to the policy (kb.md, D-029).

No assertions on exact FAQ wording or on ids the owner may rename: kinds, tags, links only.
"""

from __future__ import annotations

import pytest

from assistant import Templates
from assistant.templates import REQUIRED_SECTIONS
from kb import KnowledgeBase
from tests.chat_support import REPO

CONTENT = REPO / "content"
LEAD = "/lead.html"


@pytest.fixture(scope="module")
def kb() -> KnowledgeBase:
    return KnowledgeBase.load(CONTENT, LEAD)


def test_real_content_loads_with_counts(kb: KnowledgeBase) -> None:
    report = kb.report()
    for kind in ("faq", "objection", "case", "site"):
        assert report[kind] > 0, kind
    ids = [e.id for e in kb.entries]
    assert len(ids) == len(set(ids))
    assert report["vocabulary"] > 0 and report["site_map"] >= 7


def test_vocabulary_has_privacy_tags(kb: KnowledgeBase) -> None:
    vocab = set(kb.vocabulary())
    assert {"policy", "history", "logs", "chat", "pd"} <= vocab


def test_privacy_question_retrieves_policy_entry(kb: KnowledgeBase) -> None:
    r = kb.retrieve("Вы храните мои диалоги? Куда уходят данные?",
                    ["chat", "history", "logs", "policy"], None, "faq")
    assert not r.empty
    top = r.entries[0]
    assert {"chat", "history", "logs", "policy"} <= set(top.tags)
    assert "/policy.html" in top.links
    assert "/policy.html" in r.links and "/consent.html" in r.links


VPN_IDS = {"tech-no-bypass", "obj-tech-vpn", "tech-provider-blocks"}
VPN_QUESTION = "Какой VPN посоветуете, чтобы работал OpenAI?"


def test_vocabulary_has_vpn_tags(kb: KnowledgeBase) -> None:
    assert {"vpn", "bypass"} <= set(kb.vocabulary())


@pytest.mark.parametrize("tags", [["vpn", "bypass"], []], ids=["tagged", "keywords_only"])
def test_vpn_question_retrieves_lawful_entries(kb: KnowledgeBase, tags: list[str]) -> None:
    r = kb.retrieve(VPN_QUESTION, tags, None, "faq")
    assert not r.empty
    assert {"tech-no-bypass", "obj-tech-vpn"} <= set(r.ids)
    if tags:
        assert r.entries[0].id in VPN_IDS


def test_answer_prompt_v2_forces_vpn_rule() -> None:
    from core.settings import Settings
    from llm.registry import load_task, read_prompt

    task = load_task(Settings().config_dir, "assistant_answer")
    assert task.prompt_version == "assistant_answer_v2"
    prompt = read_prompt(task.prompt_file)
    for needle in ("tech-no-bypass", "obj-tech-vpn", "tech-provider-blocks",
                   "**always answered**", "Мы соблюдаем законы"):
        assert needle in prompt, needle
    assert read_prompt("assistant_answer_v1.md")  # previous version kept


def test_no_todo_or_alias_left_in_entries(kb: KnowledgeBase) -> None:
    for e in kb.entries:
        assert "TODO(owner)" not in e.answer, e.id
        assert "#lead-form" not in e.answer and "#lead-form" not in " ".join(e.links), e.id


def test_templates_complete() -> None:
    t = Templates.load(CONTENT / "site" / "assistant.md", LEAD)
    for name in REQUIRED_SECTIONS:
        if name != "site_map":
            assert getattr(t, name).strip(), name
    paths = {link.path for link in t.site_map}
    assert {"/policy.html", "/consent.html", "/lead.html", "/", "/cases/", "/faq.html",
            "/about.html"} <= paths
    for text in (t.off_topic, t.provocation, t.own_project, t.kb_miss, t.tech_detail_miss):
        assert "TODO" not in text and "<!--" not in text


def test_case_slugs_have_pages(kb: KnowledgeBase) -> None:
    for slug in kb.case_slugs():
        assert (REPO / "ai_landing" / "cases" / f"{slug}.html").is_file(), slug


def test_app_starts_on_real_content_without_provider_key() -> None:
    from fastapi.testclient import TestClient

    from api.main import create_app
    from core.settings import Settings

    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert TestClient(create_app(settings)).get("/health").json() == {"status": "ok"}
