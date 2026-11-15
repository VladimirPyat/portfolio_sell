"""Load + validate estimator / pricing / analogs YAML into frozen EstimatorConfig."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.settings import AppConfigError
from core.yaml_load import load_yaml

AddedBy = Literal["llm", "code"]


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TaskTypeCfg(_Frozen):
    family: str
    title_ru: str
    corpus_based: bool = False
    default_latency: str = "batch"


class GpuRuleCfg(_Frozen):
    needs_gpu_stack_keys: list[str] = Field(default_factory=list)
    min_load: str = "medium"


class ProfileFileCfg(_Frozen):
    version: int = 1
    task_types: dict[str, TaskTypeCfg]
    vocabularies: dict[str, list[str]]
    signal_maps: dict[str, dict[str, str]] = Field(default_factory=dict)
    load_tiny_max: int = Field(default=100, ge=1)
    load_medium_max: int = Field(default=10000, ge=1)
    defaults: dict[str, Any] = Field(default_factory=dict)
    allowed_languages: list[str] = Field(default_factory=lambda: ["python", "js_ts"])
    gpu_rule: GpuRuleCfg = Field(default_factory=GpuRuleCfg)
    rich_ui_min_signals: int = Field(default=1, ge=0)
    sensitive_pd_signals: list[str] = Field(default_factory=list)
    critical_accuracy_signals: list[str] = Field(default_factory=list)
    high_accuracy_signals: list[str] = Field(default_factory=list)


class QuestionFieldCfg(_Frozen):
    alternatives: list[str]
    text_ru: str


class QuestionsFileCfg(_Frozen):
    min_price_impact: float = Field(default=0.10, ge=0.0)
    max_per_round: int = Field(default=40, ge=1)
    arch_priority: list[str] = Field(default_factory=list)
    fields: dict[str, QuestionFieldCfg] = Field(default_factory=dict)
    volume_params: dict[str, str] = Field(default_factory=dict)


class TagSpecCfg(_Frozen):
    enum: list[str] = Field(default_factory=list)
    default: str = ""
    points: dict[str, int] = Field(default_factory=dict)


class TypeCfg(_Frozen):
    skeleton_units: list[str] = Field(default_factory=list)
    default_channel: str | None = None
    tags: dict[str, TagSpecCfg] = Field(default_factory=dict)
    tag_rules: list[dict[str, Any]] = Field(default_factory=list)


class TypesFileCfg(_Frozen):
    version: int = 1
    gates: dict[str, dict[str, Any]] = Field(default_factory=dict)
    modalities: list[str] = Field(default_factory=list)
    modes: list[str] = Field(default_factory=list)
    type_matrix: list[dict[str, str]] = Field(default_factory=list)
    legacy_type_map: dict[str, str] = Field(default_factory=dict)
    complexity: dict[str, int] = Field(default_factory=dict)
    hard_node_rules: list[dict[str, Any]] = Field(default_factory=list)
    kp_mode_rules: dict[str, Any] = Field(default_factory=dict)
    common_units: list[str] = Field(default_factory=list)
    types: dict[str, TypeCfg] = Field(default_factory=dict)
    materials_defaults: dict[str, list[str]] = Field(default_factory=dict)


class UnitCfg(_Frozen):
    key: str
    title_ru: str = ""
    layer: str = "Logic"
    kind: Literal["fixed", "scalable"] = "fixed"
    scale_param: str | None = None
    default_n: int | None = None
    base_hours: float | None = None
    anchors: list[dict[str, float]] = Field(default_factory=list)
    rate_class: str = "R2"
    exponent: float | None = None
    size_hours: dict[str, float] = Field(default_factory=dict)
    stack_options: list[str] = Field(default_factory=list)


class UnitsFileCfg(_Frozen):
    version: int = 1
    changelog: list[str] = Field(default_factory=list)
    units: list[UnitCfg]

    @model_validator(mode="after")
    def _unique_keys(self) -> UnitsFileCfg:
        keys = [u.key for u in self.units]
        if len(keys) != len(set(keys)):
            dupes = sorted({k for k in keys if keys.count(k) > 1})
            raise ValueError(f"units.yaml: duplicate unit keys {dupes}")
        return self


class NormalizePolicyCfg(_Frozen):
    version: int = 1
    llm_extra_cap: int = Field(default=2, ge=0)
    free_compose_cap: int = Field(default=8, ge=1)
    max_channels: int = Field(default=2, ge=1)
    max_integrations: int = Field(default=3, ge=1)
    code_added_units: dict[str, str] = Field(default_factory=dict)
    deploy_by_deployment: dict[str, str] = Field(default_factory=dict)
    ui_by_interface: dict[str, str | None] = Field(default_factory=dict)
    channel_by_name: dict[str, str] = Field(default_factory=dict)
    integration_by_name: dict[str, str] = Field(default_factory=dict)
    org_units: list[str] = Field(default_factory=list)


class RiskItemCfg(_Frozen):
    key: str
    title_ru: str
    evidence_template: str = ""
    action_template: str = ""
    signals: list[str] = Field(default_factory=list)
    min_score: float = Field(default=0.55, ge=0.0, le=1.0)


class RisksFileCfg(_Frozen):
    version: int = 1
    default_threshold: float = Field(default=0.55, ge=0.0, le=1.0)
    max_risks: int = Field(default=4, ge=0)
    risks: list[RiskItemCfg] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_keys(self) -> RisksFileCfg:
        keys = [r.key for r in self.risks]
        if len(keys) != len(set(keys)):
            raise ValueError("risks.yaml: duplicate risk keys")
        return self


class BlockKindCfg(_Frozen):
    title_ru: str
    description: str = ""


class BlocksFileCfg(_Frozen):
    version: int = 1
    llm_kinds: dict[str, BlockKindCfg]
    code_added: list[str] = Field(default_factory=list)
    code_kinds: dict[str, BlockKindCfg] = Field(default_factory=dict)


class StackOptionCfg(_Frozen):
    stack_key: str
    title_ru: str
    rationale_key: str


class StackEntryCfg(_Frozen):
    block_kind: str
    item_key: str = "*"
    when: dict[str, Any] = Field(default_factory=dict)
    options: list[StackOptionCfg]


class ClientTechRuleCfg(_Frozen):
    pattern: list[str]
    when: dict[str, Any] = Field(default_factory=dict)
    verdict: Literal["accept", "alternative", "constraint"]
    note_key: str


class StackCatalogCfg(_Frozen):
    version: int = 1
    rationales: dict[str, str] = Field(default_factory=dict)
    entries: list[StackEntryCfg] = Field(default_factory=list)
    client_tech: list[ClientTechRuleCfg] = Field(default_factory=list)


class ProfileLinkCfg(_Frozen):
    field: str
    value: str


class CatalogItemCfg(_Frozen):
    key: str
    block_kind: str
    title_ru: str
    volume_param: str | None = None
    hours: dict[str, Any]
    allowed_reasons: list[str] = Field(default_factory=list)
    added_by: AddedBy = "llm"
    profile_link: ProfileLinkCfg | None = None
    variant: list[str] | None = None


class CatalogFileCfg(_Frozen):
    version: int = 1
    changelog: list[str] = Field(default_factory=list)
    items: list[CatalogItemCfg]

    @model_validator(mode="after")
    def _unique_keys(self) -> CatalogFileCfg:
        pairs = [(i.block_kind, i.key) for i in self.items]
        if len(pairs) != len(set(pairs)):
            raise ValueError("catalog.items: duplicate (block_kind, key)")
        return self


class AddSpecCfg(_Frozen):
    add: float
    scope: list[str] = Field(default_factory=list)
    items: list[str] | None = None


class RatesFileCfg(_Frozen):
    version: int = 1
    rate: float = Field(gt=0)
    k_agent: float = Field(gt=0)
    min_project_price: float = Field(ge=0)
    test_share: dict[str, float]
    fix_share: float = Field(ge=0)
    pre_contract: dict[str, float]
    buffer: float = Field(gt=0)
    hours_per_week: float = Field(gt=0)
    hours_per_day: float = Field(gt=0)
    adds: dict[str, AddSpecCfg]
    cap: float = Field(gt=1)
    primary: Literal["effort", "analogs"] = "effort"
    rounding: dict[str, float]
    changelog: list[str] = Field(default_factory=list)
    # S2a_v2 composer
    rate_classes: dict[str, float] = Field(default_factory=dict)
    org_rate_by_tier: dict[str, str] = Field(default_factory=dict)
    prep_hours: float = Field(default=8, ge=0)
    risk_reserve: dict[str, Any] = Field(default_factory=dict)
    scale_exponent: float = Field(default=0.5, gt=0)


class AnalogsFileCfg(_Frozen):
    index_path: str = "data/analogs/index.jsonl"
    top_k: int = Field(default=15, ge=1)
    family_fallback: bool = True
    selfcheck: dict[str, float] = Field(default_factory=dict)
    confidence: dict[str, int] = Field(default_factory=dict)


class EstimatorConfig(_Frozen):
    profile: ProfileFileCfg
    questions: QuestionsFileCfg
    blocks: BlocksFileCfg
    stack: StackCatalogCfg
    catalog: CatalogFileCfg
    rates: RatesFileCfg
    analogs: AnalogsFileCfg
    types: TypesFileCfg
    units: UnitsFileCfg
    normalize_policy: NormalizePolicyCfg
    risks: RisksFileCfg
    config_dir: Path

    @property
    def catalog_by_key(self) -> dict[str, CatalogItemCfg]:
        """Map item key → config. Duplicate keys across blocks: last wins; prefer lookup_item."""
        return {i.key: i for i in self.catalog.items}

    @property
    def units_by_key(self) -> dict[str, UnitCfg]:
        return {u.key: u for u in self.units.units}

    def lookup_item(self, key: str, block_kind: str | None = None) -> CatalogItemCfg | None:
        if block_kind is not None:
            for i in self.catalog.items:
                if i.key == key and i.block_kind == block_kind:
                    return i
        return self.catalog_by_key.get(key)

    def rates_dict(self) -> dict[str, Any]:
        return self.rates.model_dump()

    def catalog_dicts(self) -> list[dict[str, Any]]:
        return [i.model_dump() for i in self.catalog.items]

    def units_dicts(self) -> dict[str, dict[str, Any]]:
        return {u.key: u.model_dump() for u in self.units.units}


def _load(path: Path, model: type[BaseModel], label: str) -> Any:
    try:
        data = load_yaml(path)
        return model.model_validate(data)
    except FileNotFoundError as exc:
        raise AppConfigError(f"{path}: missing ({label})") from exc
    except Exception as exc:
        raise AppConfigError(f"{path}: {exc}") from None


def load_estimator_config(config_dir: Path) -> EstimatorConfig:
    """Load all estimator-related YAML under `config_dir`; cross-check references."""
    config_dir = config_dir.resolve()
    profile = _load(config_dir / "estimator" / "profile.yaml", ProfileFileCfg, "profile")
    questions = _load(config_dir / "estimator" / "questions.yaml", QuestionsFileCfg, "questions")
    blocks = _load(config_dir / "estimator" / "blocks.yaml", BlocksFileCfg, "blocks")
    stack = _load(config_dir / "estimator" / "stack_catalog.yaml", StackCatalogCfg, "stack_catalog")
    catalog = _load(config_dir / "pricing" / "catalog.yaml", CatalogFileCfg, "catalog")
    rates = _load(config_dir / "pricing" / "rates.yaml", RatesFileCfg, "rates")
    analogs = _load(config_dir / "analogs" / "analogs.yaml", AnalogsFileCfg, "analogs")
    types = _load(config_dir / "estimator" / "types.yaml", TypesFileCfg, "types")
    units = _load(config_dir / "pricing" / "units.yaml", UnitsFileCfg, "units")
    normalize_policy = _load(
        config_dir / "estimator" / "normalize_policy.yaml",
        NormalizePolicyCfg,
        "normalize_policy",
    )
    risks = _load(config_dir / "estimator" / "risks.yaml", RisksFileCfg, "risks")

    _cross_check(profile, questions, blocks, stack, catalog, rates, config_dir)
    _cross_check_units(types, units, normalize_policy, rates, config_dir)

    return EstimatorConfig(
        profile=profile,
        questions=questions,
        blocks=blocks,
        stack=stack,
        catalog=catalog,
        rates=rates,
        analogs=analogs,
        types=types,
        units=units,
        normalize_policy=normalize_policy,
        risks=risks,
        config_dir=config_dir,
    )


def _cross_check_units(
    types: TypesFileCfg,
    units: UnitsFileCfg,
    policy: NormalizePolicyCfg,
    rates: RatesFileCfg,
    config_dir: Path,
) -> None:
    unit_keys = {u.key for u in units.units}
    for key in types.common_units:
        if key not in unit_keys:
            raise AppConfigError(
                f"{config_dir}/estimator/types.yaml: common unit {key!r} missing in units.yaml"
            )
    for tname, tcfg in types.types.items():
        for key in tcfg.skeleton_units:
            if key not in unit_keys:
                raise AppConfigError(
                    f"{config_dir}/estimator/types.yaml: type {tname} skeleton "
                    f"unit {key!r} missing in units.yaml"
                )
        for rule in tcfg.tag_rules:
            for key in rule.get("add_units") or []:
                if str(key) not in unit_keys:
                    raise AppConfigError(
                        f"{config_dir}/estimator/types.yaml: type {tname} tag rule "
                        f"unit {key!r} missing in units.yaml"
                    )
    for label, mapping in (
        ("code_added_units", policy.code_added_units),
        ("deploy_by_deployment", policy.deploy_by_deployment),
        ("channel_by_name", policy.channel_by_name),
        ("integration_by_name", policy.integration_by_name),
    ):
        for _k, uk in mapping.items():
            if uk and uk not in unit_keys:
                raise AppConfigError(
                    f"{config_dir}/estimator/normalize_policy.yaml: {label} "
                    f"unit {uk!r} missing in units.yaml"
                )
    for _iface, ui_unit in policy.ui_by_interface.items():
        if ui_unit is not None and ui_unit not in unit_keys:
            raise AppConfigError(
                f"{config_dir}/estimator/normalize_policy.yaml: ui unit {ui_unit!r} "
                f"missing in units.yaml"
            )
    for uk in policy.org_units:
        if uk not in unit_keys:
            raise AppConfigError(
                f"{config_dir}/estimator/normalize_policy.yaml: org_units {uk!r} "
                f"missing in units.yaml"
            )
    if rates.rate_classes:
        allowed = set(rates.rate_classes)
        for u in units.units:
            if u.rate_class not in allowed and not u.rate_class.startswith("org_"):
                # org_* may be resolved via org_rate_by_tier; still require presence
                if u.rate_class not in allowed:
                    raise AppConfigError(
                        f"{config_dir}/pricing/units.yaml: unit {u.key!r} rate_class "
                        f"{u.rate_class!r} not in rates.rate_classes"
                    )


def _cross_check(
    profile: ProfileFileCfg,
    questions: QuestionsFileCfg,
    blocks: BlocksFileCfg,
    stack: StackCatalogCfg,
    catalog: CatalogFileCfg,
    rates: RatesFileCfg,
    config_dir: Path,
) -> None:
    item_keys = {i.key for i in catalog.items}
    item_pairs = {(i.block_kind, i.key) for i in catalog.items}
    block_kinds = set(blocks.llm_kinds) | set(blocks.code_added) | set(blocks.code_kinds)
    catalog_kinds = {i.block_kind for i in catalog.items}
    for kind in catalog_kinds:
        if kind not in block_kinds:
            raise AppConfigError(
                f"{config_dir}/pricing/catalog.yaml: block_kind {kind!r} not in blocks.yaml"
            )
    for kind in blocks.code_added:
        if kind not in blocks.code_kinds and kind not in catalog_kinds:
            raise AppConfigError(
                f"{config_dir}/estimator/blocks.yaml: code_added {kind!r} unknown"
            )

    for entry in stack.entries:
        if entry.block_kind not in catalog_kinds and entry.block_kind not in block_kinds:
            raise AppConfigError(
                f"{config_dir}/estimator/stack_catalog.yaml: unknown block_kind "
                f"{entry.block_kind!r}"
            )
        if entry.item_key != "*":
            pair = (entry.block_kind, entry.item_key)
            if pair not in item_pairs and entry.item_key not in item_keys:
                raise AppConfigError(
                    f"{config_dir}/estimator/stack_catalog.yaml: unknown item_key "
                    f"{entry.item_key!r}"
                )
        for opt in entry.options:
            if opt.rationale_key not in stack.rationales:
                raise AppConfigError(
                    f"{config_dir}/estimator/stack_catalog.yaml: missing rationale "
                    f"{opt.rationale_key!r}"
                )

    # every catalog item has a when:{} fallback (exact or *)
    covered: set[str] = set()
    for entry in stack.entries:
        if entry.when:
            continue
        if entry.item_key == "*":
            for it in catalog.items:
                if it.block_kind == entry.block_kind:
                    covered.add(it.key)
        else:
            covered.add(entry.item_key)
    missing = sorted(item_keys - covered)
    if missing:
        raise AppConfigError(
            f"{config_dir}/estimator/stack_catalog.yaml: no when:{{}} fallback for "
            f"items {missing[:5]}{'…' if len(missing) > 5 else ''}"
        )

    for field in questions.fields:
        # fields should be known profile-ish names — soft: must be non-empty alternatives
        if not questions.fields[field].alternatives:
            raise AppConfigError(
                f"{config_dir}/estimator/questions.yaml: fields.{field}.alternatives empty"
            )

    for key, share in rates.test_share.items():
        if share < 0:
            raise AppConfigError(
                f"{config_dir}/pricing/rates.yaml: test_share.{key} must be >= 0"
            )

    # profile_link targets
    for it in catalog.items:
        if it.profile_link and it.profile_link.field not in questions.fields:
            # corpus_size etc. should be in questions — warn via hard check for known links
            pass

    _ = profile
