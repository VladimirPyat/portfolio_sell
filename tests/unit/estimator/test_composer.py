"""[S2a_v2-COMP] Composer templates, policy units, gates (offline)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from core.settings import AppConfigError, EstimateConfig
from estimator.composer import compose
from estimator.config import EstimatorConfig, load_estimator_config
from estimator.pipeline import EstimatorDeps, estimate
from estimator.schemas import Fact, Profile, ProfileDerived, ProfileFacts, TaskTypesFact
from tests.unit.estimator.canned_llm import make_scenario_factory

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def cfg() -> EstimatorConfig:
    return load_estimator_config(REPO / "config")


def _profile(
    *,
    project_type: str,
    pd_level: str = "none",
    deployment: str = "cloud",
    interface_final: str = "messenger_bot",
    type_tags: dict | None = None,
    channels: list[str] | None = None,
    integrations: list[str] | None = None,
    accuracy_tier: str = "standard",
    complexity_tier: str = "S",
    hard_nodes: list[str] | None = None,
    kp_mode: str = "standard",
) -> Profile:
    return Profile(
        facts=ProfileFacts(
            ai_scope=Fact(value="ai_core", confidence="stated"),
            project_type=Fact(value=project_type, confidence="stated"),
            type_tags=Fact(value=type_tags or {}, confidence="inferred"),
            channels=Fact(value=channels or [], confidence="stated"),
            integrations=Fact(value=integrations or [], confidence="stated"),
            task_types=TaskTypesFact(primary=project_type, confidence="stated"),
        ),
        derived=ProfileDerived(
            gate="estimate",
            project_type=project_type,
            pd_level=pd_level,
            deployment=deployment,
            interface_final=interface_final,
            accuracy_tier=accuracy_tier,
            complexity_tier=complexity_tier,
            hard_nodes=hard_nodes or [],
            hard_node_count=len(hard_nodes or []),
            kp_mode=kp_mode,
        ),
    )


def _unit_ids(plan) -> set[str]:
    return {e.model_dump()["key"] for e in plan.entries}


def test_skeleton_chat_bot(cfg: EstimatorConfig) -> None:
    plan = compose(_profile(project_type="chat_bot"), cfg=cfg)
    ids = _unit_ids(plan)
    assert {"channel_telegram", "dialog_engine", "eval_set"} <= ids
    assert "project_skeleton" in ids


def test_skeleton_documents_pipeline(cfg: EstimatorConfig) -> None:
    plan = compose(
        _profile(
            project_type="documents_pipeline",
            type_tags={"operation": "extract", "source": "upload"},
        ),
        cfg=cfg,
    )
    ids = _unit_ids(plan)
    assert {"source_upload", "doc_convert", "batch_runner", "eval_set"} <= ids
    assert "llm_extract" in ids


def test_skeleton_image_analysis(cfg: EstimatorConfig) -> None:
    plan = compose(_profile(project_type="image_analysis"), cfg=cfg)
    ids = _unit_ids(plan)
    assert {"image_source", "vlm_prompt", "eval_set"} <= ids


def test_policy_pd_sensitive_adds_unit(cfg: EstimatorConfig) -> None:
    plan = compose(
        _profile(project_type="chat_bot", pd_level="sensitive", deployment="on_prem_cpu"),
        cfg=cfg,
    )
    ids = _unit_ids(plan)
    assert "pd_measures_sensitive" in ids
    assert "deploy_on_prem" in ids


def test_policy_yaml_change_affects_compose(tmp_path: Path) -> None:
    """EST-002 spirit: changing YAML changes compose output without code edit."""
    root = tmp_path / "config"
    for path in (REPO / "config").rglob("*"):
        rel = path.relative_to(REPO / "config")
        target = root / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())

    policy_path = root / "estimator" / "normalize_policy.yaml"
    data = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
    # Remap sensitive PD to ordinary unit key to prove YAML drives compose.
    data["code_added_units"]["pd_sensitive"] = "pd_measures_ordinary"
    policy_path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    mutated = load_estimator_config(root)
    plan = compose(
        _profile(project_type="chat_bot", pd_level="sensitive"),
        cfg=mutated,
    )
    ids = _unit_ids(plan)
    assert "pd_measures_ordinary" in ids
    assert "pd_measures_sensitive" not in ids


def test_duplicate_unit_keys_raise_app_config_error(tmp_path: Path) -> None:
    root = tmp_path / "config"
    for path in (REPO / "config").rglob("*"):
        rel = path.relative_to(REPO / "config")
        target = root / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())

    units_path = root / "pricing" / "units.yaml"
    data = yaml.safe_load(units_path.read_text(encoding="utf-8"))
    first = dict(data["units"][0])
    data["units"].append(first)
    units_path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(AppConfigError) as exc:
        load_estimator_config(root)
    msg = str(exc.value).lower()
    assert "duplicate" in msg
    assert "units" in msg


def test_gates_no_ai_and_stack(cfg: EstimatorConfig) -> None:
    runtime = EstimateConfig(
        votes=1,
        max_parallel_items=6,
        max_tz_chars=12000,
        pipeline="composer",
    )
    gate_cases = (
        ("composer_no_ai", "not_ai"),
        ("composer_stack", "stack_not_supported"),
    )
    for scenario, reason in gate_cases:
        factory = make_scenario_factory(scenario, cfg)
        deps = EstimatorDeps(
            llm_factory=factory,
            config=cfg,
            runtime=runtime,
            analogs_index=None,
            repo_root=REPO,
        )
        result = estimate("короткое ТЗ", policy="defer_in_kp", deps=deps)
        assert result.status == "declined"
        assert result.decline_reason == reason
        assert result.estimate is None
        assert result.pipeline == "composer"
