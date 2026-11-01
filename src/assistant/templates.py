"""Шаблонные ответы и карта сайта из `content/site/assistant.md` (правит владелец)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from core.settings import AppConfigError
from kb.loader import clean_text, parse_site_map, split_front_matter, split_sections
from kb.schemas import SiteLink

REQUIRED_SECTIONS = (
    "off_topic",
    "provocation",
    "own_project",
    "kb_miss",
    "tech_detail_miss",
    "site_map",
)
REQUIRED_SITE_PATHS = ("/", "/cases/", "/faq.html", "/about.html", "/lead.html",
                       "/policy.html", "/consent.html")
# Optional sections; built-in copy is used when the owner has not added them.
DEFAULT_TECH_PUBLIC_INTRO = "Публичные материалы по этому проекту:"
DEFAULT_NDA_NOTE = "Детали этого проекта закрыты соглашением о неразглашении (NDA)."


class TemplatesError(AppConfigError):
    """Нет обязательного раздела / пути в карте сайта — падение на старте."""


@dataclass(frozen=True)
class Templates:
    off_topic: str
    provocation: str
    own_project: str
    kb_miss: str
    tech_detail_miss: str
    site_map: tuple[SiteLink, ...]
    tech_public_intro: str = DEFAULT_TECH_PUBLIC_INTRO
    nda_note: str = DEFAULT_NDA_NOTE

    @classmethod
    def load(cls, path: Path, lead_form_path: str = "/lead.html") -> Templates:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise TemplatesError(f"{path}: unreadable: {type(exc).__name__}") from None
        _, body = split_front_matter(text, str(path))
        sections = {heading: raw for heading, raw in split_sections(body)}
        cleaned = {key: clean_text(raw, lead_form_path) for key, raw in sections.items()}
        missing = [key for key in REQUIRED_SECTIONS if not cleaned.get(key)]
        if missing:
            raise TemplatesError(f"{path}: missing or empty sections: {', '.join(missing)}")
        site_map = tuple(parse_site_map(sections["site_map"]))
        paths = {link.path for link in site_map}
        absent = [p for p in REQUIRED_SITE_PATHS if p not in paths]
        if absent:
            raise TemplatesError(f"{path}: site_map lacks: {', '.join(absent)}")
        return cls(
            off_topic=cleaned["off_topic"],
            provocation=cleaned["provocation"],
            own_project=cleaned["own_project"],
            kb_miss=cleaned["kb_miss"],
            tech_detail_miss=cleaned["tech_detail_miss"],
            site_map=site_map,
            tech_public_intro=cleaned.get("tech_public_intro") or DEFAULT_TECH_PUBLIC_INTRO,
            nda_note=cleaned.get("nda_note") or DEFAULT_NDA_NOTE,
        )

    def render_site_map(self) -> str:
        return "\n".join(f"- {link.title}: {link.path}" for link in self.site_map)
