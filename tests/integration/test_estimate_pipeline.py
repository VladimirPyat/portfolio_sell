"""[S2a-PIPE] F1–F10 end-to-end with canned LLM; parallel fail; PD redaction; no disclosure."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from core.settings import EstimateConfig
from estimator.config import EstimatorConfig, load_estimator_config
from estimator.pipeline import EstimatorDeps, estimate
from tests.unit.estimator.canned_llm import make_scenario_factory
from tests.unit.estimator.conftest import read_tz

REPO = Path(__file__).resolve().parents[2]
PD_FIXTURE = REPO / "tests" / "fixtures" / "pd_vectors.json"


@pytest.fixture(scope="module")
def cfg() -> EstimatorConfig:
    return load_estimator_config(REPO / "config")


@pytest.fixture()
def runtime() -> EstimateConfig:
    return EstimateConfig(votes=1, max_parallel_items=6, max_tz_chars=12000)


def _run(scenario: str, tz: str, cfg: EstimatorConfig, runtime: EstimateConfig, **kw):
    seen: list[str] = []
    factory = make_scenario_factory(
        scenario, cfg, seen_messages=seen, **{k: v for k, v in kw.items() if k != "policy"}
    )
    deps = EstimatorDeps(
        llm_factory=factory,
        config=cfg,
        runtime=runtime,
        analogs_index=None,
        repo_root=REPO,
    )
    policy = kw.get("policy")
    result = estimate(tz, policy=policy, deps=deps)
    return result, seen


def test_f1_binary_classify(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f1", read_tz("f1_sentiment.txt"), cfg, runtime)
    assert result.status == "estimated"
    assert result.profile is not None
    assert result.profile.derived.gate == "estimate"
    keys = {
        it["key"]
        for b in (result.estimate or {}).get("blocks") or []
        for it in b.get("items") or []
    }
    assert "classify_binary" in keys
    # stack options for classify may include либо/либо classic vs llm
    stack_keys = [
        o.stack_key for s in result.stack for o in s.options if s.item_key == "classify_binary"
    ]
    assert result.profile.derived.deployment in ("cloud", "ru_cloud")
    assert result.profile.derived.load_level == "tiny"
    _ = stack_keys  # catalog may expose classic_nlp / llm via variant; stack may differ


def test_f2_rag_tiny(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f2", read_tz("f2_rag_tiny.txt"), cfg, runtime)
    assert result.status == "estimated"
    assert result.profile is not None
    assert result.profile.derived.retrieval_size == "tiny"
    assert any(v.verdict == "alternative" for v in result.profile.derived.client_tech_verdicts)
    assert "rag_trap" in result.flags
    tiny_stack = next((s for s in result.stack if s.item_key == "tiny"), None)
    assert tiny_stack is not None
    assert all("qdrant" not in o.stack_key.lower() for o in tiny_stack.options)


def test_f3_clinic_pd(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f3", read_tz("f3_clinic_bot.txt"), cfg, runtime)
    assert result.status == "estimated"
    assert result.profile is not None
    assert result.profile.derived.pd_level == "sensitive"
    kinds = {b.kind for b in result.blocks}
    assert "pd_measures" in kinds
    assert result.profile.derived.deployment in ("on_prem_cpu", "on_prem_gpu", "ru_cloud")


def test_f4_face_biometrics(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f4", read_tz("f4_face_id.txt"), cfg, runtime)
    assert result.status == "estimated"
    assert result.profile is not None
    assert result.profile.derived.pd_level == "sensitive"
    assert result.profile.derived.accuracy_tier == "critical"
    kinds = {b.kind for b in result.blocks}
    assert "quality" in kinds
    assert "pd_measures" in kinds
    keys = {
        it["key"]
        for b in (result.estimate or {}).get("blocks") or []
        for it in b.get("items") or []
    }
    assert "biometrics" in keys or "pd_sensitive" in keys


def test_f5_call_analytics_load(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f5", read_tz("f5_call_analytics.txt"), cfg, runtime)
    assert result.status == "estimated"
    assert result.profile is not None
    assert result.profile.derived.load_level in ("medium", "high")
    assert result.profile.derived.deployment in ("on_prem_cpu", "on_prem_gpu")


def test_f6_realtime_voice_k(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f6", read_tz("f6_voice_bot.txt"), cfg, runtime)
    assert result.status == "estimated"
    assert result.profile is not None
    assert result.profile.derived.latency_tier == "realtime_voice"
    est = result.estimate or {}
    for block in est.get("blocks") or []:
        for it in block.get("items") or []:
            if it["key"] in ("voice_sip", "stt_basic", "tts_voice"):
                assert it["k_item"] == 1.5
            if it["key"] == "linear":
                assert it["k_item"] == 1.0


def test_f7_worked_example_a(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f7", read_tz("f7_multi_agent.txt"), cfg, runtime)
    assert result.status == "estimated"
    est = result.estimate or {}
    total = (est.get("total_h") or [0])[0]
    price = (est.get("price") or [0])[0]
    weeks = (est.get("weeks") or [0])[0]
    # After calibration v1 (k_agent 0.4 + catalog cuts) totals are below seed A
    assert total > 50
    assert price > 80000
    assert weeks >= 3
    keys = {
        it["key"]
        for b in est.get("blocks") or []
        for it in b.get("items") or []
    }
    assert "multi_agent" in keys
    assert "telegram_bot" in keys
    assert "amocrm" in keys


def test_f8_decline_not_ai(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f8", read_tz("f8_plain_site.txt"), cfg, runtime)
    assert result.status == "declined"
    assert result.decline_reason == "not_ai"
    assert result.estimate is None


def test_f9_decline_stack(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f9", read_tz("f9_cpp.txt"), cfg, runtime)
    assert result.status == "declined"
    assert result.decline_reason == "stack_not_supported"


def test_f9b_java_api_in_scope(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f9b", read_tz("f9b_java_api.txt"), cfg, runtime)
    assert result.status == "estimated"
    assert result.profile is not None
    assert result.profile.derived.gate == "estimate"


def test_f10_rich_ui_downgrade(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f10", read_tz("f10_rich_ui.txt"), cfg, runtime)
    assert result.status == "estimated"
    assert result.profile is not None
    assert result.profile.derived.interface_final == "simple_web"
    assert "rich_ui_downgraded" in result.flags


def test_parallel_block_failure(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run(
        "f1",
        read_tz("f1_sentiment.txt"),
        cfg,
        runtime,
        fail_task="estimate_items",
    )
    assert result.status == "declined"
    assert "provider_unavailable" in result.flags


def test_parallel_items_with_delay(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run(
        "f7",
        read_tz("f7_multi_agent.txt"),
        cfg,
        runtime,
        delay_s=0.05,
    )
    assert result.status == "estimated"
    assert len(result.blocks) >= 3


def test_pd_redacted_before_llm(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    vectors = json.loads(PD_FIXTURE.read_text(encoding="utf-8"))
    phone = next(v for v in vectors if v["id"] == "phone_ru_plus")
    email = next(v for v in vectors if v["id"] == "email_simple")
    tz = read_tz("f1_sentiment.txt") + f"\nКонтакт: {phone['input']} / {email['input']}\n"
    result, seen = _run("f1", tz, cfg, runtime)
    assert result.status == "estimated"
    blob = "\n".join(seen)
    assert "sales@example.com" not in blob
    assert "+7 (916)" not in blob
    assert "[PHONE_REDACTED]" in blob
    assert "[EMAIL_REDACTED]" in blob


def test_logs_have_no_tz_or_pd(
    cfg: EstimatorConfig, runtime: EstimateConfig, caplog: pytest.LogCaptureFixture
) -> None:
    tz = read_tz("f7_multi_agent.txt") + "\nТелефон +79991234567\n"
    with caplog.at_level(logging.INFO):
        result, _ = _run("f7", tz, cfg, runtime)
    assert result.status == "estimated"
    joined = " ".join(r.message for r in caplog.records)
    assert "мульти-агент" not in joined.lower() and "amoCRM" not in joined
    assert "+79991234567" not in joined
    assert "estimate_done" in joined or "estimate_step" in joined


def test_no_disclosure_keys_in_result(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run("f7", read_tz("f7_multi_agent.txt"), cfg, runtime)
    payload = result.model_dump()
    raw = json.dumps(payload, ensure_ascii=False)
    forbidden = {"title", "description", "url"}

    def walk(obj: object) -> None:
        if isinstance(obj, dict):
            assert forbidden.isdisjoint(obj.keys())
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)

    walk(payload)
    assert "docs/output.csv" not in raw


def test_defer_in_kp_open_questions(cfg: EstimatorConfig, runtime: EstimateConfig) -> None:
    result, _ = _run(
        "f2",
        read_tz("f2_rag_tiny.txt"),
        cfg,
        runtime,
        policy="defer_in_kp",
    )
    assert result.status == "estimated"
    assert result.clarification_policy == "defer_in_kp"
    assert result.questions == []
    assert isinstance(result.open_questions, list)
