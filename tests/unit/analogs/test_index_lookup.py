"""[S2a-ANLG] Analog index load (no text fields), lookup ranking / fallback / confidence."""

from __future__ import annotations

import json
from pathlib import Path

from analogs.index import load_index
from analogs.lookup import lookup

REPO = Path(__file__).resolve().parents[3]
FORBIDDEN = frozenset({"title", "description", "url", "description_clean"})


def test_real_index_has_no_text_fields() -> None:
    path = REPO / "data" / "analogs" / "index.jsonl"
    if not path.is_file():
        return
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            assert FORBIDDEN.isdisjoint(row.keys())


def test_loader_skips_rows_with_text_fields(tmp_path: Path) -> None:
    path = tmp_path / "index.jsonl"
    good = {
        "id": "1",
        "ai_scope": "ai_core",
        "category": "faq_bot",
        "family": "text",
        "tags": ["a"],
        "budget_max": 100000,
        "timeline_max_days": 30,
        "responses": 5,
    }
    bad = {**good, "id": "2", "title": "secret title", "url": "https://example.com"}
    path.write_text(
        json.dumps(good, ensure_ascii=False)
        + "\n"
        + json.dumps(bad, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    idx = load_index(path)
    # Hard reject preferred; soft-strip still must not expose text on AnalogRow.
    ids = {r.id for r in idx.rows}
    if "2" in ids:
        row = next(r for r in idx.rows if r.id == "2")
        dumped = row.__dict__
        assert FORBIDDEN.isdisjoint(dumped.keys())
        for key in FORBIDDEN:
            assert key not in dumped
    else:
        assert ids == {"1"}


def test_missing_index_confidence_low(tmp_path: Path) -> None:
    idx = load_index(tmp_path / "missing.jsonl")
    assert idx.missing is True
    result = lookup(
        idx,
        category="faq_bot",
        family="text",
        tags=["a"],
        cfg={"top_k": 15, "family_fallback": True, "confidence": {}},
    )
    assert result.confidence == "low"
    assert result.n_similar == 0


def test_lookup_category_then_family_fallback(tmp_path: Path) -> None:
    path = tmp_path / "index.jsonl"
    rows = [
        {
            "id": "a1",
            "category": "other_cat",
            "family": "text",
            "tags": ["x", "y"],
            "budget_max": 200000,
            "timeline_max_days": 40,
            "responses": 12,
            "ai_scope": "ai_core",
        },
        {
            "id": "a2",
            "category": "other_cat",
            "family": "text",
            "tags": ["x"],
            "budget_max": 180000,
            "timeline_max_days": 35,
            "responses": 8,
            "ai_scope": "ai_core",
        },
        {
            "id": "a3",
            "category": "other_cat",
            "family": "text",
            "tags": ["z"],
            "budget_max": 150000,
            "timeline_max_days": 20,
            "responses": 4,
            "ai_scope": "ai_core",
        },
    ]
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    idx = load_index(path)
    # no category match → family fallback
    result = lookup(
        idx,
        category="faq_bot",
        family="text",
        tags=["x", "y"],
        cfg={
            "top_k": 15,
            "family_fallback": True,
            "confidence": {"high_similar": 8, "high_responses": 50, "medium_similar": 3},
        },
    )
    assert result.n_similar == 3
    assert result.confidence == "medium"
    assert result.median_budget_max is not None

    # Jaccard: a1 (x,y) ranks above a2 (x)
    exact = lookup(
        idx,
        category="other_cat",
        family="text",
        tags=["x", "y"],
        cfg={"top_k": 1, "family_fallback": False, "confidence": {}},
    )
    assert exact.n_similar == 1
    assert exact.median_budget_max == 200000
