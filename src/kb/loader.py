"""Загрузка `content/` в записи KB: front matter, разделы `##`, комментарии-метаданные (kb.md)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.logging_setup import get_logger
from core.settings import AppConfigError
from core.yaml_load import load_yaml_text
from kb.schemas import CaseInfo, Entry, EntryKind, SiteLink

log = get_logger(__name__)

LEAD_FORM_ALIASES = ("#lead-form", "/#lead-form")
MIN_ANSWER_CHARS = 20
SITE_FILES = ("about.md", "contacts.md")
ASSISTANT_FILE = "assistant.md"
FAQ_INDEX_FILE = "overview.md"

_FRONT = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)", re.S)
_HEADING = re.compile(r"^##[ \t]+(.+?)[ \t]*$", re.M)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_ENTRY_META = re.compile(r"<!--\s*(id\s*:.*?)-->", re.S)
_TODO = re.compile(r"TODO\(owner\)[^\n]*")
_ALIAS_IN_TEXT = re.compile(r"\]\(/?#lead-form\)")
_MD_LINK = re.compile(r"\[([^\]\n]*)\]\(([^)\s]+)\)")
_HTTP = re.compile(r"\Ahttps?://\S+\Z")
_KNOWN_META = frozenset({"id", "tags", "case", "related", "links", "site"})


class KbLoadError(AppConfigError):
    """Ошибка загрузки базы знаний (файл / id в сообщении) — падение на старте."""


@dataclass
class LoadStats:
    excluded: int = 0
    warnings: int = 0


def split_front_matter(text: str, source: str) -> tuple[dict[str, Any], str]:
    """Front matter (`---` YAML block at the top) + body; no block → empty dict."""
    match = _FRONT.match(text)
    if not match:
        return {}, text
    try:
        data = load_yaml_text(match.group(1), source)
    except ValueError as exc:
        raise KbLoadError(f"{source}: bad front matter: {exc}") from None
    if not isinstance(data, dict):
        raise KbLoadError(f"{source}: front matter must be a mapping")
    return data, text[match.end():]


def split_sections(body: str) -> list[tuple[str, str]]:
    """`## heading` sections → [(heading, text until next `##`)]; preamble dropped."""
    matches = list(_HEADING.finditer(body))
    out: list[tuple[str, str]] = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        out.append((match.group(1).strip(), body[match.end():end]))
    return out


def is_allowed_link(link: str) -> bool:
    """Root-absolute site path or absolute http(s) URL."""
    if link.startswith("/") and not link.startswith("//"):
        return True
    return bool(_HTTP.match(link))


def normalize_link(link: str, lead_form_path: str) -> str | None:
    """`#lead-form` alias → lead form path; disallowed shapes → None."""
    link = link.strip()
    if link in LEAD_FORM_ALIASES:
        return lead_form_path
    return link if is_allowed_link(link) else None


def clean_text(text: str, lead_form_path: str) -> str:
    """Strip HTML comments and `TODO(owner)` fragments, map the lead-form alias, tidy blanks."""
    text = _COMMENT.sub("", text)
    text = _TODO.sub("", text)
    text = _ALIAS_IN_TEXT.sub(f"]({lead_form_path})", text)
    lines: list[str] = []
    for line in text.splitlines():
        line = line.rstrip()
        if line.strip() in {"-", "*", ">"}:
            continue
        if not line.strip() and (not lines or not lines[-1].strip()):
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def _inline_links(text: str) -> list[str]:
    return [m.group(2) for m in _MD_LINK.finditer(text)]


def parse_site_map(body: str) -> list[SiteLink]:
    """`- [title](/path)` lines of the `site_map` section."""
    return [
        SiteLink(title=m.group(1).strip(), path=m.group(2).strip())
        for m in _MD_LINK.finditer(_COMMENT.sub("", body))
        if is_allowed_link(m.group(2).strip())
    ]


def parse_entry_meta(raw: str, source: str) -> dict[str, str | list[str]]:
    """`id: x; tags: [a, b]; case: none` → dict; lists for `[...]` values."""
    out: dict[str, str | list[str]] = {}
    for part in raw.split(";"):
        part = part.strip()
        if not part:
            continue
        key, sep, value = part.partition(":")
        if not sep:
            raise KbLoadError(f"{source}: bad entry metadata fragment {part[:40]!r}")
        key, value = key.strip(), value.strip()
        if value.startswith("[") and value.endswith("]"):
            out[key] = [item.strip() for item in value[1:-1].split(",") if item.strip()]
        else:
            out[key] = value
    return out


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [str(value).strip()] if str(value).strip() else []


def _as_bool(value: Any, source: str, key: str) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "yes"}:
        return True
    if text in {"false", "no"}:
        return False
    raise KbLoadError(f"{source}: {key} must be true or false")


def _as_case(value: Any) -> str | None:
    text = str(value).strip() if value is not None else ""
    return None if text.lower() in {"", "none", "null"} else text


def _unique(items: list[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(items))


class _Builder:
    def __init__(self, content_dir: Path, lead_form_path: str) -> None:
        self.content_dir = content_dir
        self.lead_form_path = lead_form_path
        self.stats = LoadStats()
        self.entries: list[Entry] = []
        self.cases: dict[str, CaseInfo] = {}
        self._ids: dict[str, str] = {}

    def rel(self, path: Path) -> str:
        return path.relative_to(self.content_dir).as_posix()

    def read(self, path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8")
        except OSError as exc:
            raise KbLoadError(f"{path}: unreadable: {type(exc).__name__}") from None

    def links(self, raw: list[str], answer: str, source: str, entry_id: str) -> tuple[str, ...]:
        out: list[str] = []
        for link in raw + _inline_links(answer):
            norm = normalize_link(link, self.lead_form_path)
            if norm is None:
                self.stats.warnings += 1
                log.warning("kb_link_dropped file=%s id=%s", source, entry_id)
                continue
            out.append(norm)
        return _unique(out)

    def add(self, entry: Entry) -> None:
        if len(re.sub(r"\s", "", entry.answer)) < MIN_ANSWER_CHARS:
            self.stats.excluded += 1
            return
        if entry.id in self._ids:
            raise KbLoadError(
                f"duplicate KB id {entry.id!r} in {entry.source_file} "
                f"(first in {self._ids[entry.id]})"
            )
        self._ids[entry.id] = entry.source_file
        self.entries.append(entry)

    def load_faq_file(self, path: Path, objection_dir: bool) -> None:
        source = self.rel(path)
        front, body = split_front_matter(self.read(path), source)
        topic = str(front.get("topic") or path.stem)
        file_kind = str(front.get("kind") or ("objection" if objection_dir else "faq"))
        if file_kind not in {"faq", "objection"}:
            raise KbLoadError(f"{source}: kind must be faq or objection")
        kind: EntryKind = "objection" if file_kind == "objection" else "faq"
        file_site = (
            _as_bool(front["site"], source, "site") if "site" in front else kind == "faq"
        )
        file_tags = _as_list(front.get("tags"))
        for heading, text in split_sections(body):
            meta_match = _ENTRY_META.search(text)
            if not meta_match:
                raise KbLoadError(f"{source}: section {heading[:60]!r} has no entry metadata")
            meta = parse_entry_meta(meta_match.group(1), source)
            entry_id = str(meta.get("id") or "").strip()
            if not entry_id or isinstance(meta.get("id"), list):
                raise KbLoadError(f"{source}: entry without id under {heading[:60]!r}")
            if "tags" not in meta:
                raise KbLoadError(f"{source}: entry {entry_id!r} has no tags")
            unknown = set(meta) - _KNOWN_META
            if unknown:
                self.stats.warnings += 1
                log.warning(
                    "kb_meta_unknown_keys file=%s id=%s n=%s", source, entry_id, len(unknown)
                )
            case = _as_case(meta.get("case"))
            tags = file_tags + _as_list(meta.get("tags")) + [topic]
            if case:
                tags.append(case)
            answer = clean_text(text, self.lead_form_path)
            site = _as_bool(meta["site"], source, "site") if "site" in meta else file_site
            self.add(
                Entry(
                    id=entry_id,
                    source_file=source,
                    kind=kind,
                    topic=topic,
                    site=site,
                    tags=_unique(tags),
                    case=case,
                    related=_unique(_as_list(meta.get("related"))),
                    links=self.links(_as_list(meta.get("links")), answer, source, entry_id),
                    question=clean_text(heading, self.lead_form_path),
                    answer=answer,
                    title=str(front.get("title") or ""),
                )
            )

    def load_case_file(self, path: Path) -> None:
        source = self.rel(path)
        front, body = split_front_matter(self.read(path), source)
        slug = str(front.get("slug") or path.stem)
        title = str(front.get("title") or slug)
        tech_public = _as_list(front.get("tech_public"))
        nda = _as_bool(front["nda"], source, "nda") if "nda" in front else False
        allowed_public = [
            link for link in tech_public if normalize_link(link, self.lead_form_path) is not None
        ]
        if len(allowed_public) != len(tech_public):
            self.stats.warnings += 1
            log.warning("kb_link_dropped file=%s id=%s", source, f"{slug}.tech_public")
        self.cases[slug] = CaseInfo(
            slug=slug, title=title, tech_public=tuple(allowed_public), nda=nda
        )
        base_links = [f"/cases/{slug}.html"]
        if front.get("demo_url"):
            base_links.append(str(front["demo_url"]))
        base_links += allowed_public
        tags = _as_list(front.get("tags")) + [slug]
        for n, (heading, text) in enumerate(split_sections(body), start=1):
            entry_id = f"case-{slug}-{n}"
            answer = clean_text(text, self.lead_form_path)
            self.add(
                Entry(
                    id=entry_id,
                    source_file=source,
                    kind="case",
                    topic="cases",
                    site=True,
                    tags=_unique(tags),
                    case=slug,
                    related=(),
                    links=self.links(base_links, answer, source, entry_id),
                    question=clean_text(heading, self.lead_form_path),
                    answer=answer,
                    title=title,
                    nda=nda,
                )
            )

    def load_site_file(self, path: Path) -> None:
        source = self.rel(path)
        front, body = split_front_matter(self.read(path), source)
        entry_id = f"site-{path.stem}"
        answer = clean_text(body, self.lead_form_path)
        title = str(front.get("title") or path.stem)
        self.add(
            Entry(
                id=entry_id,
                source_file=source,
                kind="site",
                topic="site",
                site=True,
                tags=_unique(_as_list(front.get("tags")) + [path.stem]),
                case=None,
                related=(),
                links=self.links([], answer, source, entry_id),
                question=title,
                answer=answer,
                title=title,
            )
        )


@dataclass(frozen=True)
class LoadedContent:
    entries: tuple[Entry, ...]
    cases: dict[str, CaseInfo]
    site_map: tuple[SiteLink, ...]
    excluded: int
    warnings: int


def load_content(content_dir: Path, lead_form_path: str) -> LoadedContent:
    """Read KB sources (kb.md §Sources); fail fast on structural errors or an empty KB."""
    if not content_dir.is_dir():
        raise KbLoadError(f"kb.content_dir not found: {content_dir}")
    builder = _Builder(content_dir, lead_form_path)
    faq_dir = content_dir / "faq"
    for path in sorted(faq_dir.glob("*.md")):
        if path.name != FAQ_INDEX_FILE:
            builder.load_faq_file(path, objection_dir=False)
    for path in sorted((faq_dir / "objections").glob("*.md")):
        builder.load_faq_file(path, objection_dir=True)
    for path in sorted((content_dir / "cases").glob("*.md")):
        builder.load_case_file(path)
    for name in SITE_FILES:
        path = content_dir / "site" / name
        if path.is_file():
            builder.load_site_file(path)
    if not builder.entries:
        raise KbLoadError(f"knowledge base is empty: {content_dir}")
    site_map: tuple[SiteLink, ...] = ()
    assistant_path = content_dir / "site" / ASSISTANT_FILE
    if assistant_path.is_file():
        _, body = split_front_matter(builder.read(assistant_path), builder.rel(assistant_path))
        for heading, text in split_sections(body):
            if heading == "site_map":
                site_map = tuple(parse_site_map(text))
    return LoadedContent(
        entries=tuple(builder.entries),
        cases=dict(builder.cases),
        site_map=site_map,
        excluded=builder.stats.excluded,
        warnings=builder.stats.warnings,
    )
