"""[S2a_v2-PIPE] Composer path end-to-end with canned LLM + KP assertions."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.settings import EstimateConfig
from estimator.config import EstimatorConfig, load_estimator_config
from estimator.pipeline import EstimatorDeps, estimate
from tests.unit.estimator.canned_llm import make_scenario_factory

REPO = Path(__file__).resolve().parents[2]
KP_SAMPLES = REPO / "tests" / "fixtures" / "estimator" / "kp_samples"


@pytest.fixture(scope="module")
def cfg() -> EstimatorConfig:
    return load_estimator_config(REPO / "config")


@pytest.fixture()
def runtime() -> EstimateConfig:
    return EstimateConfig(
        votes=1,
        max_parallel_items=6,
        max_tz_chars=12000,
        max_answers=40,
        max_answer_chars=2000,
        pipeline="composer",
        clarification_policy="defer_in_kp",
        output_format="plain_text",
    )


def _run(scenario: str, tz: str, cfg: EstimatorConfig, runtime: EstimateConfig, **kw):
    seen: list[str] = []
    factory = make_scenario_factory(scenario, cfg, seen_messages=seen, **kw)
    deps = EstimatorDeps(
        llm_factory=factory,
        config=cfg,
        runtime=runtime,
        analogs_index=None,
        repo_root=REPO,
    )
    result = estimate(tz, policy="defer_in_kp", deps=deps)
    return result, seen


def _unit_ids(result) -> set[str]:
    return {u.model_dump()["key"] for u in result.units}


@pytest.mark.parametrize(
    ("scenario", "tz_name", "expected_type", "skeleton"),
    [
        (
            "composer_chat",
            "a/tz.md",
            "chat_bot",
            {"channel_telegram", "dialog_engine", "eval_set"},
        ),
        (
            "composer_docs",
            "b/tz.md",
            "documents_pipeline",
            {"source_upload", "doc_convert", "batch_runner"},
        ),
        (
            "composer_image",
            "b/tz.md",
            "image_analysis",
            {"image_source", "vlm_prompt", "eval_set"},
        ),
    ],
)
def test_composer_estimated_skeleton(
    cfg: EstimatorConfig,
    runtime: EstimateConfig,
    scenario: str,
    tz_name: str,
    expected_type: str,
    skeleton: set[str],
) -> None:
    tz = (KP_SAMPLES / tz_name).read_text(encoding="utf-8")
    result, _ = _run(scenario, tz, cfg, runtime)
    assert result.status == "estimated"
    assert result.pipeline == "composer"
    assert result.profile is not None
    assert result.profile.derived.project_type == expected_type
    assert skeleton <= _unit_ids(result)
    assert result.estimate is not None
    assert result.estimate.get("price_ru")
    assert result.estimate.get("term_ru")
    assert (result.estimate.get("price") or [0])[0] > 0
    # no client hour table in KP text
    assert result.kp_text
    assert "total_h" not in result.kp_text
    assert "rate_class" not in result.kp_text
    assert result.kp is not None
    assert result.kp.get("term_ru")
    assert result.kp.get("price_ru")


def test_composer_faces_complex_and_risks(
    cfg: EstimatorConfig, runtime: EstimateConfig
) -> None:
    tz = (KP_SAMPLES / "c" / "tz.md").read_text(encoding="utf-8")
    result, _ = _run("composer_faces", tz, cfg, runtime)
    assert result.status == "estimated"
    assert result.pipeline == "composer"
    assert result.profile is not None
    # faces / biometrics → complex or standard with risks
    assert result.kp is not None
    if result.profile.derived.kp_mode == "complex_conditions":
        assert result.kp["mode"] == "complex_conditions"
        assert result.kp["price_is_orient_only"] is True
    risk_ids = {r.get("key") for r in (result.risks or [])}
    assert risk_ids & {"medicine_pd", "biometrics_faces", "on_prem_gpu"}
    if not result.risks:
        assert "## 4. Риски" not in (result.kp_text or "")


def test_composer_gates(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    for scenario, reason in (
        ("composer_no_ai", "not_ai"),
        ("composer_stack", "stack_not_supported"),
    ):
        result, _ = _run(scenario, "сайт на wordpress без ИИ", cfg, runtime)
        assert result.status == "declined"
        assert result.decline_reason == reason
        assert result.kp is None


def test_product_default_pipeline_is_composer() -> None:
    from core.settings import get_settings

    assert get_settings().profile.estimate.pipeline == "composer"


def test_bare_estimate_config_still_defaults_legacy() -> None:
    assert EstimateConfig().pipeline == "legacy"
