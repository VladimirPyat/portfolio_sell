"""Run: uv run --locked python -m dev.site_check"""

from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LANDING = REPO / "ai_landing"
SWEB = REPO / "deploy" / "sweb"

LEAD_PAGE = "lead.html"
LEAD_ACTIONS = {"/lead", "/lead.cgi"}
LEAD_FIELDS = ("phone", "email", "telegram", "max", "name", "message", "consent")
HONEYPOT_FIELD = "website"
FORM_TS_FIELD = "form_ts"
MASK_CLASS = "ym-disable-keys"
SITE_HEADER = re.compile(r"""<header\b[^>]*class=["'][^"']*\bsite-header\b.*?</header>""", re.S)
HEADER_LEAD_LINK = re.compile(r"""href\s*=\s*["'](?:\.\./)*lead\.html["']""", re.I)

# deploy/sweb scan: never open env files (except the template) or the runtime state dir.
SWEB_SKIP_DIRS = {"state", "__pycache__"}
SWEB_TEMPLATE = ".env.example"
SWEB_SECRET_PATTERNS = [
    (
        re.compile(r"(?m)^[ \t]*(?:export[ \t]+)?LEAD_SMTP_PASSWORD[ \t]*=[ \t]*[^\s#]"),
        "non-empty LEAD_SMTP_PASSWORD",
    ),
    (re.compile(r"sk-[A-Za-z0-9]{10,}"), "openai-like key"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "aws access key"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key block"),
    (
        re.compile(r"""(?i)(password|passwd|secret|token)\s*[:=]\s*["'][^"'\s]{8,}["']"""),
        "hardcoded credential",
    ),
]

SECRET_PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9]{10,}"), "openai-like key"),
    (
        re.compile(r"https?://[^\s\"']+/rest/[^\s\"']+/[0-9]+/[A-Za-z0-9]+/"),
        "bitrix webhook-like URL",
    ),
    (
        re.compile(r"BITRIX_WEBHOOK|hook/.*bitrix|bitrix24\.ru/rest/", re.I),
        "bitrix webhook hint",
    ),
]

CDN_PATTERNS = [
    (
        re.compile(r"cdn\.jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com", re.I),
        "CDN script/style host",
    ),
    (
        re.compile(r"bootstrap(@|/)|tailwindcss|react(@|/)|alpinejs|htmx\.org", re.I),
        "framework CDN hint",
    ),
    (
        re.compile(r"fonts\.googleapis\.com|fonts\.gstatic\.com", re.I),
        "external web font",
    ),
]

INLINE_STYLE = re.compile(r"""\sstyle\s*=\s*["']""", re.I)
# Layout smells: styling via bare section/h1 as primary hooks in page CSS files
TAG_STYLE_SMELL = re.compile(
    r"(?m)^\s*(section|h1|h2|h3|header|footer|nav|main|article)\s*\{"
)


class _FormParser(HTMLParser):
    """Collect <form> and control attributes of a page (stdlib parser, no deps)."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict[str, str | None]] = []
        self.controls: list[tuple[str, dict[str, str | None]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = {key.lower(): value for key, value in attrs}
        if tag == "form":
            self.forms.append(data)
        elif tag in {"input", "textarea", "select"}:
            self.controls.append((tag, data))


def _check_lead_form(path: Path) -> list[str]:
    """Rules from lead_form.md / landing-site.mdc for the lead page."""
    rel = path.relative_to(REPO)
    parser = _FormParser()
    parser.feed(path.read_text(encoding="utf-8"))
    errors: list[str] = []
    lead_forms = [
        form for form in parser.forms if (form.get("action") or "").strip() in LEAD_ACTIONS
    ]
    if len(lead_forms) != 1:
        errors.append(f"{rel}: expected one form with action in {sorted(LEAD_ACTIONS)}")
    elif (lead_forms[0].get("method") or "").lower() != "post":
        errors.append(f"{rel}: lead form method must be post")

    by_name: dict[str, dict[str, str | None]] = {}
    for tag, attrs in parser.controls:
        name = attrs.get("name") or ""
        input_type = (attrs.get("type") or "text").lower() if tag == "input" else tag
        if input_type == "file":
            errors.append(f"{rel}: file inputs are forbidden")
        if name:
            by_name.setdefault(name, attrs)
        if tag in {"input", "textarea", "select"} and input_type not in {"submit", "button"}:
            classes = (attrs.get("class") or "").split()
            if MASK_CLASS not in classes:
                errors.append(f"{rel}: control '{name or tag}' lacks Metrica mask class")

    for field in (*LEAD_FIELDS, HONEYPOT_FIELD, FORM_TS_FIELD):
        if field not in by_name:
            errors.append(f"{rel}: lead form field '{field}' missing")
    phone = by_name.get("phone")
    if phone is not None and "required" not in phone:
        errors.append(f"{rel}: phone must be required")
    consent = by_name.get("consent")
    if consent is not None:
        if (consent.get("type") or "").lower() != "checkbox":
            errors.append(f"{rel}: consent must be a checkbox")
        if "checked" in consent:
            errors.append(f"{rel}: consent must not be pre-checked")
        if "required" not in consent:
            errors.append(f"{rel}: consent must be required")
    honeypot = by_name.get(HONEYPOT_FIELD)
    if honeypot is not None and honeypot.get("tabindex") != "-1":
        errors.append(f"{rel}: honeypot must have tabindex=-1")
    form_ts = by_name.get(FORM_TS_FIELD)
    if form_ts is not None and (form_ts.get("type") or "").lower() != "hidden":
        errors.append(f"{rel}: form_ts must be a hidden input")
    return errors


def _iter_sweb_files(root: Path) -> list[Path]:
    """Files under deploy/sweb/ except env files (template allowed) and state/ caches."""
    if not root.is_dir():
        return []
    out: list[Path] = []
    for path in sorted(root.rglob("*")):
        rel_parts = path.relative_to(root).parts
        if any(part in SWEB_SKIP_DIRS for part in rel_parts[:-1]):
            continue
        name = path.name
        if name.startswith(".env") and name != SWEB_TEMPLATE:
            continue
        if path.is_file() and not path.is_symlink():
            out.append(path)
    return out


def _check_sweb_secrets() -> list[str]:
    errors: list[str] = []
    for path in _iter_sweb_files(SWEB):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        rel = path.relative_to(REPO)
        for pattern, label in SWEB_SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(f"{rel}: possible secret ({label})")
    return errors


def _iter_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    out: list[Path] = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".html", ".css", ".js", ".mjs"}:
            out.append(path)
    return out


def check() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    if not LANDING.is_dir():
        print(f"FAIL: landing missing: {LANDING}", file=sys.stderr)
        return 1

    required = [
        LANDING / "index.html",
        LANDING / "css" / "base.css",
        LANDING / "css" / "layout.css",
        LANDING / "css" / "components.css",
        LANDING / "js" / "pd_redact.js",
        LANDING / "js" / "widget.js",
        LANDING / LEAD_PAGE,
        LANDING / "thanks.html",
        LANDING / "js" / "lead_form.js",
    ]
    for path in required:
        if not path.is_file():
            errors.append(f"missing required file: {path.relative_to(REPO)}")

    for page in sorted(LANDING.rglob("*.html")):
        text = page.read_text(encoding="utf-8", errors="replace")
        header = SITE_HEADER.search(text)
        if header and not HEADER_LEAD_LINK.search(header.group(0)):
            errors.append(f"{page.relative_to(REPO)}: header lacks «Оставить заявку» → lead.html")
    if (LANDING / LEAD_PAGE).is_file():
        errors.extend(_check_lead_form(LANDING / LEAD_PAGE))
    errors.extend(_check_sweb_secrets())

    for path in _iter_files(LANDING):
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(REPO)
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(f"{rel}: possible secret ({label})")
        for pattern, label in CDN_PATTERNS:
            if pattern.search(text):
                errors.append(f"{rel}: forbidden asset ({label})")
        if path.suffix.lower() == ".html" and INLINE_STYLE.search(text):
            errors.append(f"{rel}: inline style= attribute")
        if path.suffix.lower() == ".css" and "pages/" in path.as_posix():
            if TAG_STYLE_SMELL.search(text):
                warnings.append(f"{rel}: tag-selector layout smell in page CSS")

    # Widget must mention PD warning / redact placeholders
    widget = LANDING / "js" / "widget.js"
    redact = LANDING / "js" / "pd_redact.js"
    if redact.is_file():
        rt = redact.read_text(encoding="utf-8")
        placeholders = (
            "[PHONE_REDACTED]",
            "[EMAIL_REDACTED]",
            "[TELEGRAM_REDACTED]",
            "[NUMERIC_ID_REDACTED]",
        )
        for ph in placeholders:
            if ph not in rt:
                errors.append(f"pd_redact.js missing placeholder {ph}")
    if widget.is_file():
        wt = widget.read_text(encoding="utf-8")
        if "PdRedact" not in wt:
            errors.append("widget.js does not call PdRedact")

    for w in warnings:
        print(f"WARN: {w}")
    for e in errors:
        print(f"ERROR: {e}", file=sys.stderr)

    if errors:
        print(f"site_check FAILED ({len(errors)} error(s))", file=sys.stderr)
        return 1
    print("site_check OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(check())
