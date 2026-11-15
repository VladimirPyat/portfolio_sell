"""KP-facing term_ru / price_ru bands (no per-unit hours)."""

from __future__ import annotations


def format_price_ru(price_lo: float, price_hi: float) -> str:
    lo = int(round(price_lo))
    hi = int(round(price_hi))
    if lo == hi:
        return f"{_rub(lo)}"
    return f"{_rub(lo)} – {_rub(hi)}"


def format_term_ru(
    weeks_lo: int,
    weeks_hi: int,
    *,
    days_lo: float | None = None,
    days_hi: float | None = None,
) -> str:
    if weeks_lo == weeks_hi:
        w = f"{weeks_lo} {_weeks_word(weeks_lo)}"
    else:
        w = f"{weeks_lo}–{weeks_hi} {_weeks_word(weeks_hi)}"
    if days_lo is not None and days_hi is not None and weeks_hi <= 1:
        d_lo, d_hi = int(round(days_lo)), int(round(days_hi))
        if d_lo == d_hi:
            return f"{d_lo} {_days_word(d_lo)} ({w})"
        return f"{d_lo}–{d_hi} {_days_word(d_hi)} ({w})"
    return w


def _rub(n: int) -> str:
    s = f"{n:,}".replace(",", " ")
    return f"{s} ₽"


def _weeks_word(n: int) -> str:
    n_abs = abs(n) % 100
    n1 = n_abs % 10
    if 11 <= n_abs <= 14:
        return "недель"
    if n1 == 1:
        return "неделя"
    if 2 <= n1 <= 4:
        return "недели"
    return "недель"


def _days_word(n: int) -> str:
    n_abs = abs(n) % 100
    n1 = n_abs % 10
    if 11 <= n_abs <= 14:
        return "дней"
    if n1 == 1:
        return "день"
    if 2 <= n1 <= 4:
        return "дня"
    return "дней"
