"""Per-item complexity coefficient from LLM reasons + profile modifiers."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def compute_k_item(
    *,
    block_kind: str,
    item_key: str,
    reasons: Sequence[str],
    profile_derived: Mapping[str, Any],
    adds_cfg: Mapping[str, Mapping[str, Any]],
    cap: float,
) -> tuple[float, list[str]]:
    """Return (k_item, applied add keys). Cap is inclusive upper bound."""
    applied: list[str] = []
    total = 0.0

    latency = str(profile_derived.get("latency_tier") or "")
    accuracy = str(profile_derived.get("accuracy_tier") or "")
    load = str(profile_derived.get("load_level") or "")

    profile_keys: list[str] = []
    if latency == "realtime_voice":
        profile_keys.append("realtime_voice")
    if latency == "realtime_vision":
        profile_keys.append("realtime_vision")
    if latency == "interactive":
        profile_keys.append("interactive")
    if latency == "streamed_long":
        profile_keys.append("streamed_long")
    if accuracy == "high":
        profile_keys.append("accuracy_high")
    if accuracy == "critical":
        profile_keys.append("accuracy_critical")
    if load == "high":
        profile_keys.append("load_high")

    candidates = list(reasons) + profile_keys
    for key in candidates:
        spec = adds_cfg.get(key)
        if spec is None:
            continue
        if not _in_scope(block_kind, item_key, spec):
            continue
        if key in applied:
            continue
        total += float(spec["add"])
        applied.append(key)

    k = min(float(cap), 1.0 + total)
    return k, applied


def _in_scope(block_kind: str, item_key: str, spec: Mapping[str, Any]) -> bool:
    scope = list(spec.get("scope") or [])
    items = spec.get("items")
    if scope and "*" not in scope and block_kind not in scope:
        return False
    if items is not None and item_key not in list(items):
        return False
    return True
