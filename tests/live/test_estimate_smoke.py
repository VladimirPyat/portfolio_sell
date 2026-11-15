"""[S2a/S2a_v2-LIVE] Synthetic ТЗ through real provider estimate() (composer default)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from core.settings import get_settings
from estimator import EstimatorDeps, estimate, load_estimator_config
from llm.client import create_task_client
from proposal.kp_schema import KpDocument

pytestmark = pytest.mark.live

REPO = Path(__file__).resolve().parents[2]
TZ = (REPO / "tests" / "fixtures" / "estimator" / "tz" / "f7_multi_agent.txt").read_text(
    encoding="utf-8"
)


def test_estimate_live_composer_f7_like() -> None:
    settings = get_settings()
    runtime = settings.profile.estimate
    # product default is composer; keep explicit for clarity
    assert runtime.pipeline == "composer"
    config_dir = Path(runtime.config_dir)
    if not config_dir.is_absolute():
        config_dir = settings.repo_root / config_dir
    cfg = load_estimator_config(config_dir)

    def factory(task_name: str):  # noqa: ANN202
        return create_task_client(task_name, settings=settings)

    deps = EstimatorDeps(
        llm_factory=factory,
        config=cfg,
        runtime=runtime,
        repo_root=settings.repo_root,
    )
    result = estimate(TZ, policy="defer_in_kp", deps=deps)

    assert result.status == "estimated", (result.decline_reason, result.error, result.flags)
    assert result.pipeline == "composer"
    assert result.units, "composer path must emit units"
    assert result.estimate is not None
    price = result.estimate.get("price") or [0, 0]
    weeks = result.estimate.get("weeks") or [0, 0]
    assert price[0] > 0
    assert weeks[0] >= 1
    assert result.estimate.get("price_ru")
    assert result.estimate.get("term_ru")

    unit_catalog = set(cfg.units_by_key)
    for entry in result.units:
        assert entry.model_dump()["key"] in unit_catalog

    assert result.kp is not None
    try:
        KpDocument.model_validate(result.kp)
    except ValidationError as exc:
        pytest.fail(f"KpDocument invalid: {exc}")
    assert result.kp_text
    assert len(result.kp_text.strip()) > 0
    assert "total_h" not in result.kp_text
    assert "rate_class" not in result.kp_text

    steps = {m.step for m in result.meta}
    assert "profile" in steps
    models = {m.model for m in result.meta if m.model}
    assert len(models) >= 1
