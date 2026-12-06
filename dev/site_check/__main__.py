"""Run: uv run --locked python -m dev.site_check

Проверки лендинга: секреты, CDN, inline style, форма заявки, секреты deploy/sweb;
S1 — на каждой странице config.js → pd_redact.js → widget.js, раздел «Чат-помощник»
в policy.html, нет обещаний «ПД не попадают в модель» (D-029), config.js без ключей,
widget.js без innerHTML, lead_form.js без EU form_sent, виджет зовёт /estimate mock.
"""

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
HEADER_LEAD_LINK = re.compile(r"""href\s*=\s*["'](?:/(?:\.\./)*)?lead\.html["']""", re.I)
PARTIALS_DIR = "partials"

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

CONTENT = REPO / "content"

# S1 widget: every page loads these, in this order, with a depth-correct relative path.
WIDGET_SCRIPTS = ("config.js", "pd_redact.js", "widget.js")
POLICY_PAGE = "policy.html"
POLICY_CHAT_HEADING = re.compile(r"<h2\b[^>]*>\s*Чат-помощник\s*</h2>")
# D-029: never promise that PD cannot reach the language model.
OVERCLAIM_PHRASES = ("не передаются в языковую модель", "гарантированно не попадают")
CONFIG_API_BASE = re.compile(r"""apiBase\s*:\s*["']([^"']*)["']""")
CONFIG_ESTIMATE_BASE = re.compile(r"""estimateBase\s*:\s*["']([^"']*)["']""")
CONFIG_KEY_LIKE = [
    (re.compile(r"(?i)api[_-]?key|secret|token|password|bearer"), "key-like name"),
    (re.compile(r"[A-Za-z0-9_\-]{32,}"), "long opaque string"),
]
# S3a: lead_form.js must not call the removed EU form_sent marker.
LEAD_JS_FORM_SENT_FORBIDDEN = ("/form_sent", "chat/miss")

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


def _check_widget_scripts(page: Path, text: str) -> list[str]:
    """Page includes config.js → pd_redact.js → widget.js with the right relative prefix."""
    rel = page.relative_to(REPO)
    prefix = "../" * (len(page.relative_to(LANDING).parts) - 1)
    positions: list[int] = []
    for name in WIDGET_SCRIPTS:
        src = re.escape(f"{prefix}js/{name}")
        tag = re.compile(rf"""<script\b[^>]*\bsrc\s*=\s*["']{src}["']""")
        found = tag.search(text)
        if found is None:
            return [f"{rel}: missing <script src=\"{prefix}js/{name}\">"]
        positions.append(found.start())
    if positions != sorted(positions):
        return [f"{rel}: widget scripts must load in order {', '.join(WIDGET_SCRIPTS)}"]
    return []


def _check_overclaim() -> list[str]:
    """D-029: no page, script or content file promises that PD never reaches the LLM."""
    errors: list[str] = []
    paths = [*_iter_files(LANDING)]
    if CONTENT.is_dir():
        paths.extend(sorted(CONTENT.rglob("*.md")))
    for path in paths:
        text = path.read_text(encoding="utf-8", errors="replace").lower()
        for phrase in OVERCLAIM_PHRASES:
            if phrase in text:
                errors.append(f"{path.relative_to(REPO)}: overclaim phrase «{phrase}» (D-029)")
    return errors


def _check_config_js(path: Path) -> list[str]:
    rel = path.relative_to(REPO)
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []
    found = CONFIG_API_BASE.search(text)
    if found is None:
        errors.append(f"{rel}: apiBase missing")
    elif not re.fullmatch(r"https?://[^\s/]+(/\S*)?", found.group(1)):
        errors.append(f"{rel}: apiBase must be an http(s):// URL")
    estimate = CONFIG_ESTIMATE_BASE.search(text)
    if estimate is not None and not re.fullmatch(r"https?://[^\s/]+(/\S*)?", estimate.group(1)):
        errors.append(f"{rel}: estimateBase must be an http(s):// URL")
    for pattern, label in CONFIG_KEY_LIKE:
        if pattern.search(text):
            errors.append(f"{rel}: possible secret ({label})")
    return errors


def _check_widget_js(path: Path) -> list[str]:
    """Reply text is rendered via textContent only; input masked for Metrica; D-029 policy link."""
    rel = path.relative_to(REPO)
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []
    if "PdRedact" not in text:
        errors.append(f"{rel}: does not call PdRedact")
    if "textContent" not in text:
        errors.append(f"{rel}: messages must be rendered with textContent")
    if "innerHTML" in text:
        errors.append(f"{rel}: innerHTML is forbidden (model text must never become HTML)")
    if MASK_CLASS not in text:
        errors.append(f"{rel}: widget input lacks Metrica mask class {MASK_CLASS}")
    if "/policy.html" not in text:
        errors.append(f"{rel}: pre-send note lacks the /policy.html link (D-029)")
    return errors


def _check_lead_js_no_form_sent(path: Path) -> list[str]:
    """S3a: lead_form.js must not call the EU form_sent / chat/miss marker URL."""
    rel = path.relative_to(REPO)
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []
    for needle in LEAD_JS_FORM_SENT_FORBIDDEN:
        if needle in text:
            errors.append(f"{rel}: must not call EU marker ({needle!r})")
    return errors


def _check_widget_estimate(path: Path) -> list[str]:
    """Widget opens the estimate page; the page posts /estimate with mode mock."""
    rel = path.relative_to(REPO)
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []
    if "/estimate.html" not in text:
        errors.append(f"{rel}: estimate page link missing (/estimate.html)")
    return errors


def _check_estimate_js(path: Path) -> list[str]:
    """Estimate page posts to /estimate with mode mock and renders text only."""
    rel = path.relative_to(REPO)
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []
    if "/estimate" not in text:
        errors.append(f"{rel}: estimate call missing (/estimate)")
    if not re.search(r"""mode\s*:\s*["']mock["']""", text):
        errors.append(f"{rel}: estimate mode mock missing")
    if "innerHTML" in text:
        errors.append(f"{rel}: innerHTML is forbidden")
    if "textContent" not in text:
        errors.append(f"{rel}: result must be rendered with textContent")
    estimate_page = path.parent.parent / "estimate.html"
    page_text = estimate_page.read_text(encoding="utf-8") if estimate_page.is_file() else ""
    if MASK_CLASS not in page_text:
        errors.append(f"{rel}: estimate form lacks Metrica mask class")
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
        LANDING / "js" / "config.js",
        LANDING / "js" / "pd_redact.js",
        LANDING / "js" / "widget.js",
        LANDING / "js" / "layout.js",
        LANDING / "js" / "metrika.js",
        LANDING / "js" / "estimate.js",
        LANDING / "partials" / "header.html",
        LANDING / "partials" / "footer.html",
        LANDING / "estimate.html",
        LANDING / POLICY_PAGE,
        LANDING / "yandex_cd806f8af45ddc4f.html",
        LANDING / LEAD_PAGE,
        LANDING / "thanks.html",
        LANDING / "js" / "lead_form.js",
    ]
    for path in required:
        if not path.is_file():
            errors.append(f"missing required file: {path.relative_to(REPO)}")

    header_partial = LANDING / "partials" / "header.html"
    if header_partial.is_file():
        header_text = header_partial.read_text(encoding="utf-8")
        header = SITE_HEADER.search(header_text)
        if header is None or not HEADER_LEAD_LINK.search(header.group(0)):
            errors.append(
                "ai_landing/partials/header.html: header lacks «Оставить заявку» → lead.html"
            )
        if "estimate.html" not in header_text:
            errors.append("ai_landing/partials/header.html: missing «Оценить ТЗ» link")

    for page in sorted(LANDING.rglob("*.html")):
        rel_parts = page.relative_to(LANDING).parts
        if rel_parts and rel_parts[0] == PARTIALS_DIR:
            continue
        if page.name.startswith("yandex_") and page.suffix == ".html":
            text = page.read_text(encoding="utf-8", errors="replace")
            if "Verification:" not in text:
                errors.append(f"{page.relative_to(REPO)}: Webmaster verification text missing")
            continue
        text = page.read_text(encoding="utf-8", errors="replace")
        if 'id="site-header"' not in text or 'id="site-footer"' not in text:
            errors.append(f"{page.relative_to(REPO)}: missing shared header/footer slots")
        layout_src = "../" * (len(rel_parts) - 1) + "js/layout.js"
        if f'src="{layout_src}"' not in text and f"src='{layout_src}'" not in text:
            errors.append(f"{page.relative_to(REPO)}: missing <script src=\"{layout_src}\">")
        errors.extend(_check_widget_scripts(page, text))
        metrika_src = "../" * (len(rel_parts) - 1) + "js/metrika.js"
        if f'src="{metrika_src}"' not in text and f"src='{metrika_src}'" not in text:
            errors.append(f"{page.relative_to(REPO)}: missing <script src=\"{metrika_src}\">")
        if "114902559" not in text:
            errors.append(f"{page.relative_to(REPO)}: Metrica noscript counter missing")
        if 'rel="canonical"' not in text and "rel='canonical'" not in text:
            errors.append(f"{page.relative_to(REPO)}: canonical missing")
        if 'name="description"' not in text and page.name != "thanks.html":
            errors.append(f"{page.relative_to(REPO)}: meta description missing")
    if (LANDING / LEAD_PAGE).is_file():
        errors.extend(_check_lead_form(LANDING / LEAD_PAGE))
    policy = LANDING / POLICY_PAGE
    if policy.is_file() and not POLICY_CHAT_HEADING.search(policy.read_text(encoding="utf-8")):
        errors.append(f"{policy.relative_to(REPO)}: «Чат-помощник» section heading missing (D-029)")
    if policy.is_file() and "Яндекс Метрика" not in policy.read_text(encoding="utf-8"):
        errors.append(f"{policy.relative_to(REPO)}: Metrica disclosure missing (D-029)")
    errors.extend(_check_overclaim())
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
    config_js = LANDING / "js" / "config.js"
    lead_js = LANDING / "js" / "lead_form.js"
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
        errors.extend(_check_widget_js(widget))
        errors.extend(_check_widget_estimate(widget))
    estimate_js = LANDING / "js" / "estimate.js"
    if estimate_js.is_file():
        errors.extend(_check_estimate_js(estimate_js))
    metrika_js = LANDING / "js" / "metrika.js"
    if metrika_js.is_file():
        mt = metrika_js.read_text(encoding="utf-8")
        if "114902559" not in mt:
            errors.append("ai_landing/js/metrika.js: counter id missing")
        if "webvisor: false" not in mt:
            errors.append("ai_landing/js/metrika.js: webvisor must stay off until the owner enables it")
        if "mc.yandex.ru/metrika/tag.js" not in mt:
            errors.append("ai_landing/js/metrika.js: official tag host missing")
    if config_js.is_file():
        errors.extend(_check_config_js(config_js))
    if lead_js.is_file():
        errors.extend(_check_lead_js_no_form_sent(lead_js))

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
