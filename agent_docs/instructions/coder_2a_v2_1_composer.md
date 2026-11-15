# Coder instructions — Stage 2a_v2, part 1: types / units / composer / scoring

**Role:** @Coder · **Run order:** after part 0 → **this file** → `coder_2a_v2_2_kp.md`  
**Plan:** `agent_docs/plans/stage_2a_v2.md` §§3–7,9  
**Contracts:** `project_profile.md`, `scoring.md`, `estimate_pipeline.md`, `llm_layer.md`, `guard.md`  
**Sources (RO drafts):** `stage_2a_estimation_rules.md`, `stage_2a_classification_v5.md`, `stage_2a_work_units_v1.md`, `stage_2a_cost_breakdown_v2.md`, `stack_research_2026.md`  
**Rules:** `pd-boundary.mdc`, `llm-wrapper-design.mdc`, `paths-access.mdc` (+ draft rows for `data/estimator/rule_drafts/`, estimator/pricing notes), `tooling.mdc`, `documentation.mdc`

**Run Mode:** sandbox; no new pip deps; no live LLM in this part (fake factory for scratch). Additive `src/llm` only — **do not break** assistant classify/answer paths.

**Hard rules**
- Hours / ₽ / rate class never from LLM schemas.
- Unit keys **globally unique** (PRICE-001 spirit); fail load on duplicates.
- Normalization / caps / code-added unit keys / GPU sets live in **tracked YAML policy** injected into pure functions (EST-002 spirit) — no silent hard-coded pricing policy in Python.
- Do not reintroduce C-001: any answer path uses part-0 helper.
- Legacy blocks/items may remain behind `--legacy-catalog` (or config flag); **default = composer**.
- `docs/output.csv` never read from `src/`. No secrets. Do not edit `tests/`.

---

## Acceptance criteria

1. Config loads: `types.yaml`, `units.yaml`, `rates.yaml` (R1–R4 + org), `risks.yaml` (catalog ok to stub minimal), `normalize_policy` (or equivalent section), extended `questions.yaml` (max 5–6 interactive). Duplicate unit keys → `AppConfigError`.
2. `composer.compose(profile, extras?) -> UnitPlan` applies type template + tag rules + common units + code-added policy units; ≤2 `llm_extra` keys validated against catalog; unknown type/`free` without match → research **stub** (`custom_unit` S/M/L + flags / complex mode) — no Serper yet.
3. `pricing.score_units(...)` implements `scoring.md` (√/anchors, rate classes, reserve, calendar, `term_ru`/`price_ru`); determinism property.
4. Pipeline default path: redact → classify/facts → derive → compose → stack → score → questions/defaults (no KpDocument fill yet — part 2). Gate declines still work.
5. Profile/classification aligned with v5 gates + modality×mode types (migrate prompts/schemas; map or replace legacy 17-types cleanly — document choice in progress).
6. Scratch CLI on synthetic TZ under `data/tmp/` produces units + price without hours in any LLM fake output.
7. `scripts/dev/check.sh` green; manuals updated (§ Docs); progress `READY_FOR_TEST (2a_v2 part 1)` **or** `READY_FOR_PART2` if you chain immediately into part 2 before Tester (prefer finish part 2 first for one Tester pass — then single READY_FOR_TEST after part 2).

---

## 1. Config to create / extend

| Path | Content |
|---|---|
| `config/estimator/types.yaml` | 7 types + `free`; skeleton unit keys; tag enums; hard-node rules; materials defaults; gate copy keys |
| `config/estimator/normalize_policy.yaml` | caps, ranks, code-added unit keys, channel/UI limits (move logic out of hard-coded normalize) |
| `config/estimator/risks.yaml` | closed keys + emit hints (full filter can finish in part 2) |
| `config/estimator/questions.yaml` | `max_per_round: 6`; arch-priority fields |
| `config/estimator/profile.yaml` | extend for modality/mode/gates; keep load compatible |
| `config/estimator/stack_catalog.yaml` | align entries to unit keys / layers where needed |
| `config/pricing/units.yaml` | full unit catalog seeded from work_units + calibration anchors (effective hours; no extra global k_agent) |
| `config/pricing/rates.yaml` | R1–R4, org S/M/L, buffer, hours_per_day, fix_share, reserve, min_project_price, changelog |

Legacy `catalog.yaml` / `blocks.yaml`: keep files; mark deprecated in comments / manuals.

## 2. LLM tasks (additive)

| Task | Model start | Notes |
|---|---|---|
| Evolve `estimate_profile` **or** add `estimate_classify` | qwen-plus | closed lists; type/tags/gates/signals; temperature 0; json; one repair |
| Optional `estimate_modules` | qwen-flash | ≤2 extra unit keys + scale hints only |

Deprecate default use of `estimate_blocks` / `estimate_items`. Prompts: vocabularies via `prompt_vars`; synthetic few-shots only; no CSV text.

## 3. Code modules

| Area | Work |
|---|---|
| `src/estimator/composer.py` | template + tag rules → UnitPlan |
| `src/estimator/profile_rules.py` | v5 derived: type, hard nodes, kp_mode, gates |
| `src/estimator/stack_rules.py` | match on units / layers |
| `src/estimator/pipeline.py` | default composer path; keep legacy behind flag; use part-0 input helper |
| `src/estimator/research_stub.py` | custom_unit + flags (no network) |
| `src/pricing/` | unit hour curves, rate_class amounts, reserve, formatters `term_ru`/`price_ru`; stop requiring items for default path |
| `src/estimator/config.py` | load new YAMLs + uniqueness / cross-ref checks |

Injectable deps; no `src`→`dev` imports.

## 4. CLI

Extend `python -m dev.eval estimate` (or sibling): `--pipeline composer|legacy` default `composer`; print summary with type, unit count, price/term (not full hour dump to stdout by default — optional `--verbose-hours` for owner).

## 5. Docs

- `manuals/architecture.md`: composer pipeline diagram blurb + tree for new config files; normalization policy.
- `manuals/configuration_guide.md`: units/rates/types keys, legacy flag.
- `manuals/quickstart.md`: estimate CLI composer example.
- Sync «Структура проекта» if new folders (`data/estimator/` with `.gitignore` entry for `rule_drafts/` — create dir + gitignore in part 3 is OK; part 1 may add ignore line preemptively).

## Out of scope

KpDocument fill/render, judge, Phase 2 search/clarification loop, jinja2, T-1, EST-001 (done in part 0).
