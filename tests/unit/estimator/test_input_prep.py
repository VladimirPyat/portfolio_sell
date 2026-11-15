"""[S2a_v2-EST001] Clarification answers redacted + bounded before LLM (EST-001)."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from core.settings import EstimateConfig
from estimator.config import EstimatorConfig, load_estimator_config
from estimator.input_prep import prepare_estimate_input
from estimator.pipeline import EstimatorDeps, estimate
from tests.unit.estimator.canned_llm import make_scenario_factory
from tests.unit.estimator.conftest import read_tz

REPO = Path(__file__).resolve().parents[3]
PD_FIXTURE = REPO / "tests" / "fixtures" / "pd_vectors.json"


@pytest.fixture(scope="module")
def cfg() -> EstimatorConfig:
    return load_estimator_config(REPO / "config")


def _vectors() -> list[dict[str, str]]:
    return json.loads(PD_FIXTURE.read_text(encoding="utf-8"))


def test_prepare_redacts_answer_pd_vectors() -> None:
    vectors = {v["id"]: v for v in _vectors()}
    phone = vectors["phone_ru_plus"]
    email = vectors["email_simple"]
    prepared = prepare_estimate_input(
        "ТЗ без контактов",
        [
            {"question_key": "q1", "answer_text": phone["input"]},
            {"question_key": "q2", "answer_text": email["input"]},
        ],
        max_tz_chars=12000,
        max_answers=40,
        max_answer_chars=2000,
    )
    assert not isinstance(prepared, str)
    blob = prepared.text
    assert phone["input"] not in blob
    assert email["input"] not in blob
    assert "sales@example.com" not in blob
    assert "+7 (916)" not in blob
    assert "[PHONE_REDACTED]" in blob
    assert "[EMAIL_REDACTED]" in blob
    assert prepared.n_answers == 2


def test_prepare_too_many_answers() -> None:
    err = prepare_estimate_input(
        "ok tz",
        [{"question_key": f"q{i}", "answer_text": "да"} for i in range(5)],
        max_tz_chars=12000,
        max_answers=3,
        max_answer_chars=2000,
    )
    assert err == "too_many_answers"


def test_prepare_answer_too_long() -> None:
    err = prepare_estimate_input(
        "ok tz",
        [{"question_key": "q1", "answer_text": "x" * 100}],
        max_tz_chars=12000,
        max_answers=40,
        max_answer_chars=50,
    )
    assert err == "answer_too_long"


def test_prepare_empty_answer() -> None:
    err = prepare_estimate_input(
        "ok tz",
        [{"question_key": "q1", "answer_text": ""}],
        max_tz_chars=12000,
        max_answers=40,
        max_answer_chars=2000,
    )
    assert err == "empty_answer"


def test_pipeline_answers_redacted_before_llm(
    cfg: EstimatorConfig, caplog: pytest.LogCaptureFixture
) -> None:
    vectors = {v["id"]: v for v in _vectors()}
    phone = vectors["phone_ru_plus"]
    email = vectors["email_simple"]
    tg = vectors["telegram_at"]
    seen: list[str] = []
    runtime = EstimateConfig(
        votes=1,
        max_parallel_items=6,
        max_tz_chars=12000,
        max_answers=40,
        max_answer_chars=2000,
        pipeline="composer",
    )
    factory = make_scenario_factory("composer_chat", cfg, seen_messages=seen)
    deps = EstimatorDeps(
        llm_factory=factory,
        config=cfg,
        runtime=runtime,
        analogs_index=None,
        repo_root=REPO,
    )
    answers = [
        {"question_key": "channel", "answer_text": phone["input"]},
        {"question_key": "contact", "answer_text": email["input"]},
        {"question_key": "handle", "answer_text": tg["input"]},
    ]
    with caplog.at_level(logging.INFO):
        result = estimate(
            read_tz("f1_sentiment.txt"),
            policy="defer_in_kp",
            answers=answers,
            deps=deps,
        )
    assert result.status == "estimated"
    assert result.error is None
    blob = "\n".join(seen)
    assert phone["input"] not in blob
    assert email["input"] not in blob
    assert tg["input"] not in blob
    assert "sales@example.com" not in blob
    assert "+7 (916)" not in blob
    assert "@v_pyatnitsky" not in blob
    assert "[PHONE_REDACTED]" in blob
    assert "[EMAIL_REDACTED]" in blob
    assert "[TELEGRAM_REDACTED]" in blob
    joined_logs = " ".join(r.message for r in caplog.records)
    assert phone["input"] not in joined_logs
    assert email["input"] not in joined_logs
    assert "sales@example.com" not in joined_logs


def test_pipeline_rejects_too_many_answers(cfg: EstimatorConfig) -> None:
    runtime = EstimateConfig(
        votes=1,
        max_answers=2,
        max_answer_chars=2000,
        max_tz_chars=12000,
        pipeline="composer",
    )
    factory = make_scenario_factory("composer_chat", cfg)
    deps = EstimatorDeps(
        llm_factory=factory,
        config=cfg,
        runtime=runtime,
        analogs_index=None,
        repo_root=REPO,
    )
    result = estimate(
        "короткое ТЗ для бота FAQ",
        answers=[
            {"question_key": "a", "answer_text": "один"},
            {"question_key": "b", "answer_text": "два"},
            {"question_key": "c", "answer_text": "три"},
        ],
        deps=deps,
    )
    assert result.status == "declined"
    assert result.error == "too_many_answers"
    assert "too_many_answers" in result.flags
