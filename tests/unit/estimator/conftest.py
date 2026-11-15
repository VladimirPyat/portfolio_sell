"""Shared fixtures for estimator unit tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.settings import EstimateConfig
from estimator.config import EstimatorConfig, load_estimator_config

REPO = Path(__file__).resolve().parents[3]
FIXTURES = REPO / "tests" / "fixtures" / "estimator"


@pytest.fixture(scope="module")
def estimator_cfg() -> EstimatorConfig:
    return load_estimator_config(REPO / "config")


@pytest.fixture()
def runtime() -> EstimateConfig:
    return EstimateConfig(
        clarification_policy="ask_now",
        output_format="html_blank",
        max_clarification_rounds=1,
        max_tz_chars=12000,
        max_parallel_items=6,
        votes=1,
        config_dir="config",
    )


@pytest.fixture()
def tz_dir() -> Path:
    return FIXTURES / "tz"


def read_tz(name: str) -> str:
    return (FIXTURES / "tz" / name).read_text(encoding="utf-8")
