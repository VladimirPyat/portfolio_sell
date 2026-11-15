"""Item hour shapes: base / per_unit / segments / tiers / manual."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def _as_range(value: int | float | tuple[float, float] | list[float]) -> tuple[float, float]:
    if isinstance(value, (list, tuple)):
        lo, hi = float(value[0]), float(value[1])
        return (lo, hi) if lo <= hi else (hi, lo)
    v = float(value)
    return (v, v)


def item_hours(
    hours_cfg: Mapping[str, Any],
    volume: Mapping[str, list[int] | tuple[int, int]] | None,
    *,
    volume_param: str | None = None,
    extra_volume: Mapping[str, list[int] | tuple[int, int]] | None = None,
    has_scans: bool = False,
) -> tuple[float, float] | None:
    """Return [min, max] hours for one catalog item, or None for manual."""
    if hours_cfg.get("manual"):
        return None

    if "tiers" in hours_cfg:
        tiers: Mapping[str, float] = hours_cfg["tiers"]
        # corpus_sync: volume may carry corpus_updates as a pseudo key, else default static
        tier_key = "static"
        if volume:
            # corpus_updates / tier key, or volume_param as tier name
            for key in ("corpus_updates", "tier", volume_param or ""):
                if key and key in volume:
                    vals = volume[key]
                    tier_key = str(vals[0]) if isinstance(vals, (list, tuple)) else str(vals)
                    break
        h = float(tiers.get(tier_key, tiers.get("static", 0)))
        return (h, h)

    if "segments" in hours_cfg:
        return _segment_hours(hours_cfg["segments"], volume, volume_param, extra_volume)

    base = float(hours_cfg.get("base", 0))
    per_unit = float(hours_cfg.get("per_unit", 0))
    units_included = float(hours_cfg.get("units_included", 0))
    scans_extra = float(hours_cfg.get("scans_extra", 0))

    if volume_param and volume and volume_param in volume:
        lo_u, hi_u = _as_range(volume[volume_param])  # type: ignore[arg-type]
        lo = base + per_unit * max(0.0, lo_u - units_included)
        hi = base + per_unit * max(0.0, hi_u - units_included)
    else:
        lo = hi = base

    if has_scans and scans_extra:
        lo += scans_extra
        hi += scans_extra
    return (lo, hi)


def _segment_hours(
    segments: list[Mapping[str, Any]],
    volume: Mapping[str, list[int] | tuple[int, int]] | None,
    volume_param: str | None,
    extra_volume: Mapping[str, list[int] | tuple[int, int]] | None,
) -> tuple[float, float]:
    if not volume_param or not volume or volume_param not in volume:
        # default to first segment base (n=0 / minimal)
        seg = segments[0]
        return (float(seg["base"]), float(seg["base"]))

    lo_n, hi_n = _as_range(volume[volume_param])  # type: ignore[arg-type]
    n_filters_lo = n_filters_hi = 0.0
    if extra_volume and "n_filters" in extra_volume:
        n_filters_lo, n_filters_hi = _as_range(extra_volume["n_filters"])  # type: ignore[arg-type]
    elif volume and "n_filters" in volume:
        n_filters_lo, n_filters_hi = _as_range(volume["n_filters"])  # type: ignore[arg-type]

    def one(n: float, n_filters: float) -> float:
        for seg in segments:
            frm = float(seg.get("from", 0))
            to = seg.get("to")
            if to is None:
                in_range = n >= frm
            else:
                in_range = frm <= n <= float(to)
            if not in_range:
                continue
            base = float(seg["base"])
            per_unit = float(seg.get("per_unit", 0))
            units_included = float(seg.get("units_included", 0))
            h = base + per_unit * max(0.0, n - units_included)
            if seg.get("matching_extra"):
                # 45 + 3·min(10, N_cat) + 2·max(0, N_cat − 10) + 2·N_filters
                h = base + 3.0 * min(10.0, n) + 2.0 * max(0.0, n - 10.0) + 2.0 * n_filters
            return h
        # fallback last
        return float(segments[-1]["base"])

    return (one(lo_n, n_filters_lo), one(hi_n, n_filters_hi))
