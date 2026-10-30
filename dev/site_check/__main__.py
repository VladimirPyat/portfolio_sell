"""Run: uv run --locked python -m dev.site_check"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LANDING = REPO / "ai_landing"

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
    ]
    for path in required:
        if not path.is_file():
            errors.append(f"missing required file: {path.relative_to(REPO)}")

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
