"""Подбор записей KB по тегам / кейсу / словам + связанные возражения (kb.md §Retrieval)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from kb.schemas import Entry, Retrieval, SiteLink
from kb.vocab import stems

W_TAG = 3
W_CASE = 3
W_TOPIC = 2
W_KEYWORD = 1
BOOST_OBJECTION = 2
BOOST_FAQ = 1


@dataclass(frozen=True)
class RetrieveLimits:
    max_entries: int
    max_related: int
    max_context_chars: int


def score_entry(
    entry: Entry,
    entry_stems: frozenset[str],
    query_stems: frozenset[str],
    tags: frozenset[str],
    case: str | None,
    kind: str | None,
) -> int:
    """`3·|tags∩| + 3·case + 2·topic + 1·keywords`; kind boost only for entries already scoring."""
    score = W_TAG * len(tags & set(entry.tags))
    if case and entry.case == case:
        score += W_CASE
    if entry.topic in tags:
        score += W_TOPIC
    score += W_KEYWORD * len(query_stems & entry_stems)
    if score <= 0:
        return 0
    if kind == "objection" and entry.kind == "objection":
        score += BOOST_OBJECTION
    elif kind == "faq" and entry.kind in {"faq", "case", "site"}:
        score += BOOST_FAQ
    return score


def render_entry(entry: Entry) -> str:
    question = f"{entry.title} — {entry.question}" if entry.kind == "case" else entry.question
    lines = [f"[{entry.id}] Q: {question}", f"A: {entry.answer}"]
    if entry.links:
        lines.append("Links: " + ", ".join(entry.links))
    return "\n".join(lines)


def _related(selected: Sequence[Entry], entries: Sequence[Entry], by_id: dict[str, Entry],
             limit: int) -> list[Entry]:
    """Both directions: objections that point at a selected entry + `related` of selected ones."""
    chosen = {e.id for e in selected}
    out: list[Entry] = []

    def take(entry: Entry | None) -> None:
        if entry is not None and entry.id not in chosen and len(out) < limit:
            chosen.add(entry.id)
            out.append(entry)

    for sel in selected:
        for rel_id in sel.related:
            take(by_id.get(rel_id))
        for other in entries:
            if other.kind == "objection" and sel.id in other.related:
                take(other)
    return out


def retrieve(
    entries: Sequence[Entry],
    entry_stems: dict[str, frozenset[str]],
    site_map: Iterable[SiteLink],
    *,
    query_text: str,
    tags: Iterable[str],
    case: str | None,
    kind: str | None,
    limits: RetrieveLimits,
) -> Retrieval:
    tag_set = frozenset(tags)
    query_stems = stems(query_text)
    scored = [
        (score_entry(e, entry_stems[e.id], query_stems, tag_set, case, kind), i, e)
        for i, e in enumerate(entries)
    ]
    ranked = [e for s, _, e in sorted((x for x in scored if x[0] > 0),
                                      key=lambda x: (-x[0], x[1]))]
    selected = ranked[: limits.max_entries]
    if not selected:
        return Retrieval(entries=(), ids=(), links=(), context_text="")
    by_id = {e.id: e for e in entries}
    picked = selected + _related(selected, entries, by_id, limits.max_related)

    blocks = [render_entry(e) for e in picked]
    sep = "\n\n"
    while len(picked) > 1 and len(sep.join(blocks)) > limits.max_context_chars:
        picked.pop()
        blocks.pop()
    context = sep.join(blocks)
    if len(context) > limits.max_context_chars:
        context = context[: limits.max_context_chars]

    links: list[str] = []
    for e in picked:
        links.extend(e.links)
    links.extend(link.path for link in site_map)
    return Retrieval(
        entries=tuple(picked),
        ids=tuple(e.id for e in picked),
        links=tuple(dict.fromkeys(links)),
        context_text=context,
    )
