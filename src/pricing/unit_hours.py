"""Unit hour curves: fixed base, √ scale, log-log anchors (scoring.md)."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any


def _as_range(value: object) -> tuple[float, float]:
    if isinstance(value, Mapping):
        first = next(iter(value.values()))
        v = float(first)
        return (v, v)
    if isinstance(value, (list, tuple)):
        lo, hi = float(value[0]), float(value[1])
        return (lo, hi) if lo <= hi else (hi, lo)
    v = float(value)  # type: ignore[arg-type]
    return (v, v)


def _round_h(h: float, step: float = 0.1) -> float:
    if step <= 0:
        return h
    return round(h / step) * step


def unit_hours(
    unit_cfg: Mapping[str, Any],
    volume: Mapping[str, list[int] | tuple[int, int]] | None,
    *,
    scale_exponent: float = 0.5,
    custom_size: str | None = None,
    hour_step: float = 0.1,
) -> tuple[float, float]:
    """Return [min, max] hours for one unit from units.yaml config."""
    if unit_cfg.get("key") == "custom_unit" or unit_cfg.get("size_hours"):
        sizes = unit_cfg.get("size_hours") or {"S": 11, "M": 16, "L": 28}
        size = (custom_size or "M").upper()
        h = float(sizes.get(size, sizes.get("M", 16)))
        return (_round_h(h, hour_step), _round_h(h, hour_step))

    kind = str(unit_cfg.get("kind") or "fixed")
    if kind == "fixed" or not unit_cfg.get("scale_param"):
        base = float(unit_cfg.get("base_hours") or 0)
        return (_round_h(base, hour_step), _round_h(base, hour_step))

    param = str(unit_cfg["scale_param"])
    default_n = float(unit_cfg.get("default_n") or 1)
    if volume and param in volume:
        n_lo, n_hi = _as_range(volume[param])
    else:
        n_lo = n_hi = default_n

    anchors = list(unit_cfg.get("anchors") or [])
    if anchors:
        return (
            _round_h(_anchor_hours(anchors, n_lo), hour_step),
            _round_h(_anchor_hours(anchors, n_hi), hour_step),
        )

    base = float(unit_cfg.get("base_hours") or 0)
    exp = float(unit_cfg.get("exponent") or scale_exponent)

    def curve(n: float) -> float:
        if default_n <= 0:
            return base
        n = max(n, 0.0)
        return float(base * (n / default_n) ** exp)

    return (_round_h(curve(n_lo), hour_step), _round_h(curve(n_hi), hour_step))


def _anchor_hours(anchors: Sequence[Mapping[str, Any]], n: float) -> float:
    pts = sorted(
        ((float(a["n"]), float(a["hours"])) for a in anchors if float(a["n"]) > 0),
        key=lambda x: x[0],
    )
    if not pts:
        return 0.0
    n = max(float(n), 1e-9)
    if n <= pts[0][0]:
        return pts[0][1]
    if n >= pts[-1][0]:
        # extrapolate with last segment slope in log-log if possible
        if len(pts) >= 2:
            return _loglog(pts[-2], pts[-1], n)
        return pts[-1][1]
    for i in range(len(pts) - 1):
        if pts[i][0] <= n <= pts[i + 1][0]:
            return _loglog(pts[i], pts[i + 1], n)
    return pts[-1][1]


def _loglog(a: tuple[float, float], b: tuple[float, float], n: float) -> float:
    n0, h0 = a
    n1, h1 = b
    if n0 <= 0 or n1 <= 0 or h0 <= 0 or h1 <= 0:
        # linear fallback
        if n1 == n0:
            return h0
        t = (n - n0) / (n1 - n0)
        return h0 + t * (h1 - h0)
    ln_n0, ln_n1 = math.log(n0), math.log(n1)
    ln_h0, ln_h1 = math.log(h0), math.log(h1)
    t = (math.log(n) - ln_n0) / (ln_n1 - ln_n0)
    return math.exp(ln_h0 + t * (ln_h1 - ln_h0))
