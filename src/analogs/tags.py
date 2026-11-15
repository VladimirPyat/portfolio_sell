"""Build analog index / lookup tags from a Profile (prefixed fact keys)."""

from __future__ import annotations

from typing import Any


def build_analog_tags(profile: Any) -> list[str]:
    """Secondary types + integrations / UI / formats / PD / load with prefixes."""
    tags: list[str] = []
    facts = profile.facts
    tags.extend(str(s) for s in (facts.task_types.secondary or []) if s)
    for name in facts.integrations.value or []:
        tags.append(f"int:{name}")
    iface = facts.interface.value
    if iface and iface != "unknown":
        tags.append(f"ui:{iface}")
    for fmt in facts.data_formats.value or []:
        tags.append(f"fmt:{fmt}")
    for sig in facts.pd_signals.value or []:
        tags.append(f"pd:{sig}")
    for sig in facts.load_signals.value or []:
        tags.append(f"load:{sig}")
    return sorted(set(tags))
