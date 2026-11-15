"""[S2a-CFG] Estimator / pricing / analogs config load + cross-checks."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from core.settings import AppConfigError, EstimateConfig, get_settings
from estimator.config import load_estimator_config

REPO = Path(__file__).resolve().parents[3]


def test_load_real_config_ok() -> None:
    cfg = load_estimator_config(REPO / "config")
    assert cfg.rates.rate == 1500
    assert cfg.rates.k_agent == 0.4
    assert cfg.rates.min_project_price == 30000
    assert cfg.profile.load_tiny_max == 100
    assert cfg.profile.load_medium_max == 10000
    assert cfg.catalog.items
    assert cfg.stack.entries


def test_estimate_section_votes_validation() -> None:
    from pydantic import ValidationError

    EstimateConfig(votes=1)
    EstimateConfig(votes=3)
    with pytest.raises(ValidationError):
        EstimateConfig(votes=2)  # type: ignore[arg-type]


def test_tracked_app_yaml_has_estimate() -> None:
    settings = get_settings()
    est = settings.profile.estimate
    assert est.max_tz_chars == 12000
    assert est.max_parallel_items == 6
    assert est.votes in (1, 3)
    assert est.pipeline == "composer"
    assert est.max_answers == 40
    assert est.max_answer_chars == 2000


def test_units_catalog_keys_globally_unique() -> None:
    cfg = load_estimator_config(REPO / "config")
    ids = [u.key for u in cfg.units.units]
    assert len(ids) == len(set(ids))
    assert cfg.normalize_policy.code_added_units
    assert cfg.types.types["chat_bot"].skeleton_units



def _copy_tree(src: Path, dst: Path) -> None:
    for path in src.rglob("*"):
        rel = path.relative_to(src)
        target = dst / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())


def test_cross_ref_unknown_block_kind(tmp_path: Path) -> None:
    root = tmp_path / "config"
    _copy_tree(REPO / "config", root)
    cat_path = root / "pricing" / "catalog.yaml"
    data = yaml.safe_load(cat_path.read_text(encoding="utf-8"))
    data["items"].append(
        {
            "key": "ghost_item",
            "block_kind": "not_a_real_block",
            "title_ru": "x",
            "added_by": "llm",
            "hours": {"base": 1},
            "allowed_reasons": [],
        }
    )
    cat_path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(AppConfigError) as exc:
        load_estimator_config(root)
    msg = str(exc.value)
    assert "catalog.yaml" in msg
    assert "not_a_real_block" in msg


def test_cross_ref_missing_rationale(tmp_path: Path) -> None:
    root = tmp_path / "config"
    _copy_tree(REPO / "config", root)
    stack_path = root / "estimator" / "stack_catalog.yaml"
    data = yaml.safe_load(stack_path.read_text(encoding="utf-8"))
    data["entries"][0]["options"][0]["rationale_key"] = "missing_rationale_xyz"
    stack_path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(AppConfigError) as exc:
        load_estimator_config(root)
    assert "stack_catalog.yaml" in str(exc.value)
    assert "missing_rationale_xyz" in str(exc.value)


def test_bad_rates_test_share(tmp_path: Path) -> None:
    root = tmp_path / "config"
    _copy_tree(REPO / "config", root)
    rates_path = root / "pricing" / "rates.yaml"
    data = yaml.safe_load(rates_path.read_text(encoding="utf-8"))
    data["test_share"]["standard"] = -0.1
    rates_path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(AppConfigError) as exc:
        load_estimator_config(root)
    assert "rates.yaml" in str(exc.value)
    assert "test_share" in str(exc.value)


def test_catalog_keys_unique_per_block_kind() -> None:
    cfg = load_estimator_config(REPO / "config")
    pairs = [(i.block_kind, i.key) for i in cfg.catalog.items]
    assert len(pairs) == len(set(pairs))
    # email_send appears in two blocks
    keys = [i.key for i in cfg.catalog.items]
    assert keys.count("email_send") >= 2
