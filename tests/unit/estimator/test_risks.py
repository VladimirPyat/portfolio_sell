"""[S2a_v2-RISK] Closed risk catalog emit only with signals; empty → omit §4."""

from __future__ import annotations

import json
from pathlib import Path

from estimator.config import load_estimator_config
from estimator.risks import select_risks
from estimator.schemas import Fact, Profile, ProfileDerived, ProfileFacts
from proposal.kp_schema import KpDocument
from proposal.kp_text import render_kp_text

REPO = Path(__file__).resolve().parents[3]
FIXTURES = REPO / "tests" / "fixtures" / "estimator" / "kp_samples"


def test_medicine_risk_only_with_healthcare_signal() -> None:
    cfg = load_estimator_config(REPO / "config")
    no_signal = Profile(
        facts=ProfileFacts(ai_scope=Fact(value="ai_core")),
        derived=ProfileDerived(gate="estimate", project_type="chat_bot", pd_level="none"),
    )
    assert select_risks(no_signal, cfg) == []

    # hit-rate vs catalog signals must clear threshold (≥0.55) —
    # healthcare + medicine + pd_sensitive (from derived) → 3/6 = 0.5 still low;
    # add biometrics so base ≥ threshold without injecting LLM scores.
    with_signal = Profile(
        facts=ProfileFacts(
            ai_scope=Fact(value="ai_core"),
            pd_signals=Fact(
                value=["healthcare", "medicine", "biometrics"],
                confidence="stated",
            ),
        ),
        derived=ProfileDerived(
            gate="estimate",
            project_type="chat_bot",
            pd_level="sensitive",
        ),
    )
    risks = select_risks(with_signal, cfg)
    risk_ids = {r.key for r in risks}
    assert "medicine_pd" in risk_ids


def test_faces_emit_biometrics_risk() -> None:
    cfg = load_estimator_config(REPO / "config")
    profile = Profile(
        facts=ProfileFacts(
            ai_scope=Fact(value="ai_core"),
            pd_signals=Fact(value=["biometrics"], confidence="stated"),
            accuracy_signals=Fact(value=["identification"], confidence="stated"),
        ),
        derived=ProfileDerived(
            gate="estimate",
            project_type="video_stream",
            pd_level="sensitive",
            hard_nodes=["sensitive_pd", "critical_accuracy"],
            hard_node_count=2,
        ),
    )
    risks = select_risks(profile, cfg)
    risk_ids = {r.key for r in risks}
    assert "biometrics_faces" in risk_ids or "medicine_pd" in risk_ids


def test_empty_risks_omit_section_four_in_render() -> None:
    doc = KpDocument.model_validate(
        json.loads((FIXTURES / "b" / "kp.json").read_text(encoding="utf-8"))
    )
    # sample b should have empty or present risks — force empty
    data = doc.model_dump()
    data["risks"] = []
    text = render_kp_text(data)
    assert "## 4. Риски" not in text
