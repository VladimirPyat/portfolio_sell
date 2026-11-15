"""[S2a-PROF] Profile derivation rules, thresholds, gate, RAG trap, rich-UI."""

from __future__ import annotations

from estimator.config import EstimatorConfig
from estimator.profile_rules import code_added_blocks, derive_profile
from estimator.schemas import (
    ClientLanguageFact,
    ClientTechFact,
    Fact,
    ProfileFacts,
    TaskTypesFact,
)


def _facts(**kwargs: object) -> ProfileFacts:
    base = ProfileFacts(
        ai_scope=Fact(value="ai_core", confidence="stated", evidence="t"),
        task_types=TaskTypesFact(
            primary="faq_bot", secondary=[], confidence="stated", evidence="t"
        ),
        client_language=ClientLanguageFact(
            value="python", required=False, confidence="inferred", evidence="t"
        ),
    )
    return base.model_copy(update=kwargs)


def test_defaults_and_assumptions(estimator_cfg: EstimatorConfig) -> None:
    facts = ProfileFacts(
        ai_scope=Fact(confidence="unknown"),
        task_types=TaskTypesFact(primary="faq_bot", confidence="stated", evidence="t"),
    )
    profile = derive_profile(facts, estimator_cfg)
    assert profile.derived.gate == "estimate"
    assert profile.derived.pd_level == "none"
    assert profile.derived.load_level == "tiny"
    assert any(a.field == "ai_scope" for a in profile.assumptions)


def test_load_thresholds_100_10000(estimator_cfg: EstimatorConfig) -> None:
    tiny = derive_profile(
        _facts(requests_per_day=Fact(value=100, confidence="stated", evidence="n")),
        estimator_cfg,
    )
    med = derive_profile(
        _facts(requests_per_day=Fact(value=101, confidence="stated", evidence="n")),
        estimator_cfg,
    )
    high = derive_profile(
        _facts(requests_per_day=Fact(value=10001, confidence="stated", evidence="n")),
        estimator_cfg,
    )
    assert tiny.derived.load_level == "tiny"
    assert med.derived.load_level == "medium"
    assert high.derived.load_level == "high"


def test_gpu_never_for_tiny(estimator_cfg: EstimatorConfig) -> None:
    facts = _facts(
        task_types=TaskTypesFact(
            primary="voice_bot", confidence="stated", evidence="v"
        ),
        pd_signals=Fact(value=["healthcare"], confidence="stated", evidence="p"),
        deploy_explicit=Fact(value="on_prem_required", confidence="stated", evidence="d"),
        load_signals=Fact(value=["single_user"], confidence="stated", evidence="l"),
        requests_per_day=Fact(value=10, confidence="stated", evidence="n"),
    )
    profile = derive_profile(facts, estimator_cfg)
    assert profile.derived.deployment == "on_prem_cpu"
    assert profile.derived.deployment != "on_prem_gpu"


def test_gate_no_ai_and_cpp_required(estimator_cfg: EstimatorConfig) -> None:
    no_ai = derive_profile(_facts(ai_scope=Fact(value="no_ai", confidence="stated")), estimator_cfg)
    assert no_ai.derived.gate == "decline"
    assert no_ai.derived.decline_reason == "not_ai"

    cpp = derive_profile(
        _facts(
            client_language=ClientLanguageFact(
                value="cpp", required=True, confidence="stated", evidence="c++"
            )
        ),
        estimator_cfg,
    )
    assert cpp.derived.gate == "decline"
    assert cpp.derived.decline_reason == "stack_not_supported"

    java_api = derive_profile(
        _facts(
            client_language=ClientLanguageFact(
                value="java", required=False, confidence="stated", evidence="api"
            )
        ),
        estimator_cfg,
    )
    assert java_api.derived.gate == "estimate"


def test_pd_sensitive_healthcare_and_biometrics(estimator_cfg: EstimatorConfig) -> None:
    clinic = derive_profile(
        _facts(pd_signals=Fact(value=["healthcare"], confidence="stated", evidence="h")),
        estimator_cfg,
    )
    assert clinic.derived.pd_level == "sensitive"
    face = derive_profile(
        _facts(
            pd_signals=Fact(value=["biometrics"], confidence="stated", evidence="b"),
            accuracy_signals=Fact(value=["identification"], confidence="stated", evidence="a"),
        ),
        estimator_cfg,
    )
    assert face.derived.pd_level == "sensitive"
    assert face.derived.accuracy_tier == "critical"


def test_rich_ui_downgrade(estimator_cfg: EstimatorConfig) -> None:
    profile = derive_profile(
        _facts(
            interface=Fact(value="rich_web_app", confidence="stated", evidence="ui"),
            rich_ui_signals=Fact(value=[], confidence="stated", evidence="none"),
        ),
        estimator_cfg,
    )
    assert profile.derived.interface_final == "simple_web"
    assert "rich_ui_downgraded" in profile.flags


def test_rag_trap_client_tech(estimator_cfg: EstimatorConfig) -> None:
    facts = _facts(
        corpus_size=Fact(value="tiny", confidence="stated", evidence="5 files"),
        client_tech=Fact(
            value=[ClientTechFact(name="Qdrant", kind="service")],
            confidence="stated",
            evidence="RAG",
        ),
    )
    profile = derive_profile(facts, estimator_cfg)
    assert profile.derived.retrieval_size == "tiny"
    assert any(v.verdict == "alternative" for v in profile.derived.client_tech_verdicts)
    assert "rag_trap" in profile.flags


def test_code_added_blocks_pd_quality_deploy(estimator_cfg: EstimatorConfig) -> None:
    clinic = derive_profile(
        _facts(
            pd_signals=Fact(value=["healthcare"], confidence="stated", evidence="h"),
            deploy_explicit=Fact(value="on_prem_required", confidence="stated", evidence="d"),
        ),
        estimator_cfg,
    )
    added = {k: keys for k, _, keys in code_added_blocks(clinic, estimator_cfg)}
    assert "pd_measures" in added
    assert "pd_sensitive" in added["pd_measures"]
    assert "deployment" in added

    critical = derive_profile(
        _facts(
            pd_signals=Fact(value=["biometrics"], confidence="stated", evidence="b"),
            accuracy_signals=Fact(
                value=["identification"], confidence="stated", evidence="a"
            ),
            deploy_explicit=Fact(value="on_prem_required", confidence="stated", evidence="d"),
        ),
        estimator_cfg,
    )
    added_c = {k: keys for k, _, keys in code_added_blocks(critical, estimator_cfg)}
    assert "quality" in added_c
    assert "eval_dataset" in added_c["quality"]
    assert "biometrics" in added_c["pd_measures"]


def test_ordinary_pd_ru_cloud(estimator_cfg: EstimatorConfig) -> None:
    profile = derive_profile(
        _facts(
            pd_signals=Fact(value=["clients_contacts"], confidence="stated", evidence="p"),
            deploy_explicit=Fact(value="cloud_ok", confidence="stated", evidence="d"),
        ),
        estimator_cfg,
    )
    assert profile.derived.pd_level == "ordinary"
    assert profile.derived.deployment == "ru_cloud"


def test_chain_load_medium(estimator_cfg: EstimatorConfig) -> None:
    profile = derive_profile(
        _facts(
            load_signals=Fact(
                value=["chain_branches", "all_calls"], confidence="stated", evidence="l"
            )
        ),
        estimator_cfg,
    )
    assert profile.derived.load_level == "medium"
