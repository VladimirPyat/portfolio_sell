"""Антиспам и проверка источника: honeypot, окно времени заполнения, Origin/Referer, HTTPS."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from lead_handler.config import LeadConfig
from lead_handler.validate import FIELD_FORM_TS, FIELD_HONEYPOT

SECONDS_PER_HOUR = 3600
MS_PER_SECOND = 1000
HTTPS = "https"

ORIGIN_OK = "ok"
ORIGIN_FORBIDDEN = "forbidden"
ORIGIN_UNAVAILABLE = "unavailable"


def honeypot_filled(form: Mapping[str, str]) -> bool:
    """Скрытое поле `website` заполнено → бот."""
    return bool(form.get(FIELD_HONEYPOT, "").strip())


def fill_time_out_of_window(form: Mapping[str, str], now: datetime, cfg: LeadConfig) -> bool:
    """`form_ts` (мс Unix, ставит JS) вне окна `[min_fill_seconds, max_form_age_hours]`.

    Нет `form_ts` (без JS) → проверка пропускается; нечисловое значение → вне окна.
    """
    raw = form.get(FIELD_FORM_TS, "").strip()
    if not raw:
        return False
    try:
        rendered_ms = int(raw)
    except ValueError:
        return True
    elapsed = now.timestamp() - rendered_ms / MS_PER_SECOND
    return elapsed < cfg.min_fill_seconds or elapsed > cfg.max_form_age_hours * SECONDS_PER_HOUR


def _normalize_origin(value: str) -> str | None:
    parts = urlsplit(value.strip())
    if not parts.scheme or not parts.netloc:
        return None
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}"


def request_origin(environ: Mapping[str, Any]) -> str | None:
    """`Origin`, иначе `scheme://host` из `Referer`; `None`, если ни того ни другого."""
    origin = str(environ.get("HTTP_ORIGIN") or "")
    if origin and origin != "null":
        return _normalize_origin(origin)
    referer = str(environ.get("HTTP_REFERER") or "")
    return _normalize_origin(referer) if referer else None


def request_is_https(environ: Mapping[str, Any]) -> bool:
    """Запрос пришёл по HTTPS (CGI `HTTPS`, `REQUEST_SCHEME`, WSGI scheme или прокси-заголовок)."""
    if str(environ.get("HTTPS", "")).lower() in {"on", "1"}:
        return True
    for key in ("REQUEST_SCHEME", "wsgi.url_scheme", "HTTP_X_FORWARDED_PROTO"):
        if str(environ.get(key, "")).lower() == HTTPS:
            return True
    return False


def check_origin(environ: Mapping[str, Any], cfg: LeadConfig) -> str:
    """Вердикт по профилю: dev — `allowed_origins`; prod — `site_origin`.

    При `require_https` и Origin, и сам запрос должны быть HTTPS.
    """
    if cfg.is_prod and not cfg.site_origin:
        return ORIGIN_UNAVAILABLE
    origin = request_origin(environ)
    if origin is None:
        return ORIGIN_FORBIDDEN
    allowed = {cfg.site_origin.lower()} if cfg.is_prod else {o.lower() for o in cfg.allowed_origins}
    if origin not in allowed:
        return ORIGIN_FORBIDDEN
    if cfg.require_https and (
        urlsplit(origin).scheme != HTTPS or not request_is_https(environ)
    ):
        return ORIGIN_FORBIDDEN
    return ORIGIN_OK
