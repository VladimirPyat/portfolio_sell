"""Load YAML configs from disk (no secrets expected in files)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def load_yaml(path: Path) -> Any:
    """Parse a YAML file; raise FileNotFoundError / ValueError on problems."""
    if not path.is_file():
        raise FileNotFoundError(f"YAML not found: {path}")
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if data is None:
        raise ValueError(f"YAML empty: {path}")
    return data


def load_yaml_text(text: str, source: str) -> Any:
    """Parse a YAML fragment (e.g. markdown front matter); `source` names it in errors."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ValueError(f"YAML invalid: {source}: {exc}") from None
    if data is None:
        raise ValueError(f"YAML empty: {source}")
    return data
