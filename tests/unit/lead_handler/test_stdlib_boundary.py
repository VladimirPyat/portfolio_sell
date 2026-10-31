"""`deploy/sweb` code imports only the standard library (and its own package)."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

from .helpers import REPO

SWEB = REPO / "deploy" / "sweb"
SOURCES = sorted(SWEB.joinpath("lead_handler").glob("*.py")) + [
    SWEB / "public_html" / "lead.cgi",
    SWEB / "probe" / "probe.cgi",
]
ALLOWED_LOCAL = {"lead_handler"}


def _top_level_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path.name}: relative import"
            if node.module:
                names.add(node.module.split(".")[0])
    return names


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: p.name)
def test_imports_stdlib_only(path: Path) -> None:
    imports = _top_level_imports(path)
    assert imports, path
    foreign = {n for n in imports if n not in sys.stdlib_module_names and n not in ALLOWED_LOCAL}
    assert foreign == set(), f"{path.name}: {sorted(foreign)}"


def test_cgi_files_have_lf_and_shebang() -> None:
    for path in (SWEB / "public_html" / "lead.cgi", SWEB / "probe" / "probe.cgi"):
        raw = path.read_bytes()
        assert b"\r" not in raw, path.name
        assert raw.startswith(b"#!/usr/bin/python3"), path.name
