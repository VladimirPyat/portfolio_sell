"""[S2a_v2-KP] Golden KpDocument → plain-text render for samples a/b/c."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from proposal.kp_schema import KpContacts, KpDocument, KpRisk, KpStackRow, KpStage
from proposal.kp_text import render_kp_text

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "estimator" / "kp_samples"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


@pytest.mark.parametrize("sample_id", ["a", "b", "c"])
def test_golden_render_matches(sample_id: str) -> None:
    folder = FIXTURES / sample_id
    doc = KpDocument.model_validate(
        json.loads((folder / "kp.json").read_text(encoding="utf-8"))
    )
    got = render_kp_text(doc)
    golden = (folder / "kp_rendered.txt").read_text(encoding="utf-8")
    assert _norm(got) == _norm(golden)
    assert got == golden


def test_render_omits_hour_table() -> None:
    folder = FIXTURES / "a"
    doc = KpDocument.model_validate(
        json.loads((folder / "kp.json").read_text(encoding="utf-8"))
    )
    text = render_kp_text(doc)
    # client KP: no internal hours / rate dump
    assert "total_h" not in text
    assert "rate_class" not in text
    assert "hours" not in text.lower()
    assert "| unit |" not in text.lower()


def test_validator_rejects_overlong_risk_prose() -> None:
    with pytest.raises(ValidationError):
        KpRisk(
            key="medicine_pd",
            title="x",
            evidence="Первое. Второе. Третье. Четвёртое предложение лишнее.",
            action="Одно предложение.",
        )


def test_validator_rejects_too_many_arch_questions() -> None:
    contacts = KpContacts(
        brand="X",
        year=2026,
        email="a@b.co",
        telegram="https://t.me/x",
        telegram_label="@x",
    )
    stages = [
        KpStage(key="mvp", deliverable="a"),
        KpStage(key="demo", deliverable="b"),
        KpStage(key="handover", deliverable="c"),
    ]
    stack = [KpStackRow(layer="L", choice="C")]
    with pytest.raises(ValidationError):
        KpDocument(
            mode="standard",
            title_subject="тест",
            inputs=["вход"],
            outputs=["выход"],
            stack=stack,
            stages=stages,
            term_ru="1 неделя",
            price_ru="30 000 ₽",
            price_is_orient_only=False,
            arch_questions=[f"Вопрос {i}?" for i in range(7)],
            contacts=contacts,
        )
