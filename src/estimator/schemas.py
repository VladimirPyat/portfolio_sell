"""Estimator pydantic schemas (project_profile.md, estimate_pipeline.md, scoring.md)."""

from __future__ import annotations

from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")

Confidence = Literal["stated", "inferred", "unknown"]
Gate = Literal["estimate", "decline"]
DeclineReason = Literal["not_ai", "stack_not_supported", "illegal", "other"]
EstimateStatus = Literal["estimated", "declined"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Fact(_Strict, Generic[T]):
    value: T | None = None
    confidence: Confidence = "unknown"
    evidence: str | None = Field(default=None, max_length=200)


class ClientTechFact(_Strict):
    name: str
    kind: Literal["library", "service", "language", "pattern"]


class ClientLanguageFact(_Strict):
    value: str | None = None
    required: bool = False
    confidence: Confidence = "unknown"
    evidence: str | None = Field(default=None, max_length=200)


class TaskTypesFact(_Strict):
    primary: str | None = None
    secondary: list[str] = Field(default_factory=list)
    confidence: Confidence = "unknown"
    evidence: str | None = Field(default=None, max_length=200)


class ProfileFacts(_Strict):
    ai_scope: Fact[str] = Field(default_factory=Fact)
    out_of_scope_reason: Fact[str | None] = Field(default_factory=Fact)
    simpler_possible: Fact[str | None] = Field(default_factory=Fact)
    # S2a_v2 classification (optional during migration; code derives from legacy if absent)
    gate_signal: Fact[str | None] = Field(default_factory=Fact)
    modality: Fact[str | None] = Field(default_factory=Fact)
    mode: Fact[str | None] = Field(default_factory=Fact)
    project_type: Fact[str | None] = Field(default_factory=Fact)
    classification_reason: Fact[str | None] = Field(default_factory=Fact)
    channels: Fact[list[str]] = Field(default_factory=lambda: Fact[list[str]](value=[]))
    type_tags: Fact[dict[str, Any]] = Field(
        default_factory=lambda: Fact[dict[str, Any]](value={})
    )
    integration_kind: Fact[str | None] = Field(default_factory=Fact)
    task_types: TaskTypesFact = Field(default_factory=TaskTypesFact)
    functions_count: Fact[str] = Field(default_factory=Fact)
    rules_clarity: Fact[str] = Field(default_factory=Fact)
    custom_training: Fact[str] = Field(default_factory=Fact)
    corpus_size: Fact[str] = Field(default_factory=Fact)
    corpus_updates: Fact[str] = Field(default_factory=Fact)
    data_formats: Fact[list[str]] = Field(
        default_factory=lambda: Fact[list[str]](value=[])
    )
    labeled_data: Fact[str] = Field(default_factory=Fact)
    pd_signals: Fact[list[str]] = Field(default_factory=lambda: Fact[list[str]](value=[]))
    load_signals: Fact[list[str]] = Field(
        default_factory=lambda: Fact[list[str]](value=[])
    )
    users_per_day: Fact[float | None] = Field(default_factory=Fact)
    requests_per_day: Fact[float | None] = Field(default_factory=Fact)
    fps_required: Fact[float | None] = Field(default_factory=Fact)
    deploy_explicit: Fact[str] = Field(default_factory=Fact)
    interface: Fact[str] = Field(default_factory=Fact)
    rich_ui_signals: Fact[list[str]] = Field(
        default_factory=lambda: Fact[list[str]](value=[])
    )
    accuracy_signals: Fact[list[str]] = Field(
        default_factory=lambda: Fact[list[str]](value=[])
    )
    latency_signals: Fact[list[str]] = Field(
        default_factory=lambda: Fact[list[str]](value=[])
    )
    integrations: Fact[list[str]] = Field(
        default_factory=lambda: Fact[list[str]](value=[])
    )
    client_tech: Fact[list[ClientTechFact]] = Field(
        default_factory=lambda: Fact[list[ClientTechFact]](value=[])
    )
    client_language: ClientLanguageFact = Field(default_factory=ClientLanguageFact)
    content_languages: Fact[str] = Field(default_factory=Fact)


class Assumption(_Strict):
    field: str
    value_used: Any
    source: Literal["default", "inferred"]


class ClientTechVerdict(_Strict):
    name: str
    verdict: Literal["accept", "alternative", "constraint"]
    note_key: str


class ProfileDerived(_Strict):
    gate: Gate = "estimate"
    decline_reason: DeclineReason | None = None
    pd_level: str = "none"
    load_level: str = "tiny"
    deployment: str = "cloud"
    accuracy_tier: str = "standard"
    latency_tier: str = "batch"
    interface_final: str = "messenger_bot"
    retrieval_size: str | None = None
    client_tech_verdicts: list[ClientTechVerdict] = Field(default_factory=list)
    project_type: str = "free"
    hard_nodes: list[str] = Field(default_factory=list)
    hard_node_count: int = 0
    complexity_tier: str = "S"
    kp_mode: str = "standard"


class Profile(_Strict):
    facts: ProfileFacts
    derived: ProfileDerived
    assumptions: list[Assumption] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    prompt_version: str | None = None
    model: str | None = None


class BlockPlan(_Strict):
    kind: str
    purpose_ru: str = Field(default="", max_length=150)
    added_by: Literal["llm", "code"] = "llm"


class WorkItem(_Strict):
    block_kind: str
    key: str
    volume: dict[str, list[int]] | None = None
    volume_source: Literal["stated", "assumed"] | None = None
    reasons: list[str] = Field(default_factory=list)
    evidence: str | None = Field(default=None, max_length=200)


class UnitPlanEntry(_Strict):
    key: str
    volume: dict[str, list[int]] | None = None
    volume_source: Literal["stated", "assumed", "default"] | None = None
    source: Literal["template", "tag", "llm_extra", "custom", "code", "policy"] = "template"
    rate_class_override: str | None = None
    custom_size: str | None = None


class UnitPlan(_Strict):
    entries: list[UnitPlanEntry] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    custom_sizes: dict[str, str] = Field(default_factory=dict)


class StackOption(_Strict):
    stack_key: str
    title_ru: str
    rationale_key: str


class StackChoice(_Strict):
    block_kind: str
    item_key: str | None = None
    options: list[StackOption] = Field(default_factory=list)


class QuestionOut(_Strict):
    key: str
    text_ru: str
    default_used: Any = None
    impact_pct: float
    direction: str
    kind: str = "profile"


class StepMeta(_Strict):
    step: str
    model: str | None = None
    prompt_version: str | None = None
    tokens: int | None = None
    latency_ms: int | None = None
    dropped_values: int = 0
    repair_used: bool = False


class EstimateResult(_Strict):
    status: EstimateStatus
    decline_reason: DeclineReason | None = None
    profile: Profile | None = None
    blocks: list[BlockPlan] = Field(default_factory=list)
    units: list[UnitPlanEntry] = Field(default_factory=list)
    stack: list[StackChoice] = Field(default_factory=list)
    estimate: dict[str, Any] | None = None
    risks: list[dict[str, Any]] = Field(default_factory=list)
    kp: dict[str, Any] | None = None
    kp_text: str | None = None
    questions: list[QuestionOut] = Field(default_factory=list)
    open_questions: list[QuestionOut] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    clarification_policy: str = "ask_now"
    output_format: str = "html_blank"
    clarification_rounds_used: int = 0
    pipeline: str = "composer"
    meta: list[StepMeta] = Field(default_factory=list)
    error: str | None = None


# --- LLM raw response wrappers (extra fields forbidden on nested facts) ---


class ProfileLlmOut(_Strict):
    """Top-level JSON from estimate_profile; tolerant parse into ProfileFacts."""

    model_config = ConfigDict(extra="ignore")

    ai_scope: dict[str, Any] | None = None
    out_of_scope_reason: dict[str, Any] | None = None
    simpler_possible: dict[str, Any] | None = None
    gate_signal: dict[str, Any] | None = None
    modality: dict[str, Any] | None = None
    mode: dict[str, Any] | None = None
    project_type: dict[str, Any] | None = None
    classification_reason: dict[str, Any] | None = None
    channels: dict[str, Any] | None = None
    type_tags: dict[str, Any] | None = None
    integration_kind: dict[str, Any] | None = None
    task_types: dict[str, Any] | None = None
    functions_count: dict[str, Any] | None = None
    rules_clarity: dict[str, Any] | None = None
    custom_training: dict[str, Any] | None = None
    corpus_size: dict[str, Any] | None = None
    corpus_updates: dict[str, Any] | None = None
    data_formats: dict[str, Any] | None = None
    labeled_data: dict[str, Any] | None = None
    pd_signals: dict[str, Any] | None = None
    load_signals: dict[str, Any] | None = None
    users_per_day: dict[str, Any] | None = None
    requests_per_day: dict[str, Any] | None = None
    fps_required: dict[str, Any] | None = None
    deploy_explicit: dict[str, Any] | None = None
    interface: dict[str, Any] | None = None
    rich_ui_signals: dict[str, Any] | None = None
    accuracy_signals: dict[str, Any] | None = None
    latency_signals: dict[str, Any] | None = None
    integrations: dict[str, Any] | None = None
    client_tech: dict[str, Any] | None = None
    client_language: dict[str, Any] | None = None
    content_languages: dict[str, Any] | None = None


class BlocksLlmOut(_Strict):
    model_config = ConfigDict(extra="ignore")

    blocks: list[dict[str, Any]] = Field(default_factory=list)


class ItemsLlmOut(_Strict):
    model_config = ConfigDict(extra="ignore")

    items: list[dict[str, Any]] = Field(default_factory=list)
