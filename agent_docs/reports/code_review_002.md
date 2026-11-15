# Code Review CR-002

## Scope and verdict

- Scope: uncommitted `src/estimator/` (all modules), with secondary evidence from `config/estimator/` and `agent_docs/contracts/estimate_pipeline.md`. Focus modules: `steps.py`, `pipeline.py`, `profile_rules.py`, `normalize_items.py`, `schemas.py`.
- Focus: **maintainability / architecture / coding-rule hygiene** that make a **module rewrite** preferable to incremental patching. Not a full-repo security re-review.
- Relation to CR-001: privacy (EST-001) appears addressed via `input_prep.py`. Product-policy hardcoding (C-003) and catalog key collision (C-002) remain as **open CR-001 CRITICAL residuals** and are **not re-counted** here; this report cites them only as rewrite drivers.
- Verification: static review of source + config; no production code changed. Offline tests not re-run for this ticket (hygiene record).
- Verdict: **PASS_WITH_WARNINGS**
- Counts: **CRITICAL 0 (new) · IMPORTANT 8 · NICE-TO-HAVE 4**

The verdict follows `review-process.mdc`: no new CRITICAL → not FAIL; IMPORTANT present → PASS_WITH_WARNINGS. Linter-owned issues are excluded from these counts.

## Representative flows traced

### Composer path (default, S2a_v2)

1. `estimate()` prepares/redacts TZ (+ answers) (`pipeline.py` → `input_prep.py`).
2. `run_profile_step` LLM JSON + inline coerce (`steps.py`) → `derive_profile` (`profile_rules.py`).
3. Gate decline or `compose()` (`composer.py` + `normalize_policy.yaml`) → `score_units` / analogs / `match_stack_units`.
4. Assumption questions + `select_risks` + lazy `proposal` KP fill inside the same pipeline module.

### Legacy path (flag)

Same profile step, then `run_blocks_step` / parallel `run_items_step`, **hard-coded** `normalize_work_items`, `code_added_blocks`, key-only `catalog_by_key`, `score` / `match_stack`. Contract marks this path deprecated as mainline (`estimate_pipeline.md`).

## Process note (rule attachment)

`backend-coding.mdc` is `alwaysApply: false` and glob-scoped. Agents that generate or edit `src/estimator/` without attaching that rule can miss “no magic numbers / pass via arguments / Russian public docstrings” guidance even when the rule exists. This is a **process risk** for future agent coding quality, not a production defect. Do not edit `.cursor/`; if tightening is desired, propose under `agent_docs/drafts/cursor_rules/`.

## Findings

### I-001 — `steps.py` mixes LLM I/O, JSON repair, coerce/normalize, and step orchestration

- Severity: **IMPORTANT**
- Criterion: **RC-7 Quality/config/docs**, **RC-4 Architecture** (layering / single responsibility)
- Evidence: one module holds fence+JSON parse (`steps.py:41-55`), call+repair (`:58-88`), generic fact coerce (`:104-142`), ~200-line `normalize_profile_facts` (`:145-350`), majority merge (`:395-418`), and profile/blocks/items runners (`:353-534`). Domain steps import the concrete LLM client types (`:26`).
- Impact: any change to transport, schema tolerance, or vocabulary policy touches the same file; reviews and tests cannot isolate concerns; incremental refactors keep re-breaking neighbors.
- Fix guidance: **rewrite** into narrow modules (e.g. structured-call helper, fact normalizer driven by schema/config, thin step runners). Keep prompts under `src/llm/prompts/estimate_*` and vocabs under `config/estimator/`.

### I-002 — Magic policy numbers and repeated inline coerce instead of shared constants/config

- Severity: **IMPORTANT**
- Criterion: **RC-7 Quality** (and overlaps **RC-3** / open CR-001 C-003 for product caps)
- Evidence:
  - Evidence truncate `200` via scattered `isinstance` + slice (`steps.py:119-120, 181-182, 259-260, 285-286, 300-301, 522-523`) while schemas already declare `max_length=200` (`schemas.py:24, 36, 43, 150`).
  - `purpose_ru` hard-truncated to `150` (`steps.py:451`) vs `BlockPlan` field max (`schemas.py:140`).
  - When `votes > 1`, loop is hard-coded `for _ in range(3)` (`steps.py:384`) — ignores the numeric `votes` argument beyond the `<= 1` branch.
  - Legacy inject hard-codes `eval_dataset` volume `[100, 100]` (`pipeline.py:379-380`).
  - Confidence / tech-kind string sets repeated inline (`steps.py:115-117, 177-179, 255-257, 276-278`).
- Impact: limits drift from schema; vote count lies; calibration requires code edits; hygiene fails `backend-coding.mdc` “no magic numbers”.
- Fix guidance: single coerce path reading limits from schema/config; `votes` must equal iteration count; move remaining product constants into YAML (see also EST-002).

### I-003 — Unreadable condition chains and fat rule procedures without policy objects

- Severity: **IMPORTANT**
- Criterion: **RC-7 Quality**, **RC-4 Architecture**
- Evidence:
  - `normalize_profile_facts` is a long sequence of near-identical `_fact` / null→`[]` blocks (`steps.py:191-226, 228-348`).
  - `derive_deployment` / `_on_prem` / `derive_latency_tier` / `derive_gate` are nested if/elif chains with embedded sets (`profile_rules.py:204-237, 417-441, 458-503`); GPU task types hard-coded (`:498`).
  - Legacy `normalize_items.py` encodes caps, preference orders, and drop rules as Python control flow (`normalize_items.py:108-303`) while composer already has `config/estimator/normalize_policy.yaml`.
- Impact: behavior is hard to explain, test in isolation, or move to config; dual policies (composer YAML vs legacy Python) diverge.
- Fix guidance: rewrite with explicit checker/policy objects (or declarative YAML tables) and one composition path; delete or quarantine legacy normalizer after composer is sole mainline.

### I-004 — Wide parameter lists instead of context / request dataclasses

- Severity: **IMPORTANT**
- Criterion: **RC-7 Quality** (`backend-coding.mdc`: pass data via arguments — prefer structured context over long kwargs)
- Evidence: `derive_hard_nodes` takes seven keyword scalars plus facts/cfg (`profile_rules.py:267-278`); `run_items_step` / `run_blocks_step` pass `tz_text`, `block`, `derived`, `client`, `cfg` separately (`steps.py:421-463`); `match_stack` / scoring call sites pack many parallel dumps (`pipeline.py:435-491`); `_estimate_composer` / `_estimate_legacy` share long keyword bags (`pipeline.py:166-173, 344-351`).
- Impact: call sites become copy-paste; adding one field forces signature churn across layers; harder to mock and type as a unit.
- Fix guidance: introduce immutable context objects (e.g. `ProfileContext`, `StepRequest`, `ScoreInput`) at rewrite boundaries; keep `EstimatorDeps` as the outer composition root.

### I-005 — Public APIs lack Russian docstrings required by invariants / RC-7

- Severity: **IMPORTANT**
- Criterion: **RC-7 Quality/config/docs**; invariants LANGUAGE (docstrings Russian for public APIs)
- Evidence: module and function docs are English one-liners or absent for public entrypoints — e.g. `estimate`, `EstimatorDeps` (`pipeline.py:59-77`), `normalize_profile_facts` / `run_*_step` (`steps.py:145-359`), `derive_*` / `code_added_blocks` (`profile_rules.py:19-26, 204+`), `normalize_work_items` (`normalize_items.py:26-33`), almost all `schemas.py` public models (English module string only), `compose` (`composer.py:13-19`), `load_estimator_config` (`config.py:312-313`). Exception: package `__init__` has a short Russian summary (`__init__.py:1`).
- Impact: role/boundary documentation is inconsistent with project rules; next agent/human cannot rely on docstrings for contracts.
- Fix guidance: on rewrite, add concise Russian docstrings on every public function/class (purpose, inputs, outputs, exceptions); keep English in contracts/commits.

### I-006 — Dual mainline (composer + legacy) inside one orchestration module

- Severity: **IMPORTANT**
- Criterion: **RC-4 Architecture**, contract `estimate_pipeline.md` (legacy deprecated as default)
- Evidence: `pipeline.py` implements both `_estimate_composer` and `_estimate_legacy` (~565 lines total), including ThreadPool item fan-out, analogs, sensitivity questions, and KP assembly. Legacy still uses lossy `catalog_by_key` (`pipeline.py:444`; `config.py:277-279`) despite `lookup_item(block_kind=…)` existing (`config.py:285-290`). Composer path mixes estimator orchestration with `proposal.kp_fill` / `kp_text` via lazy import and broad `except Exception` (`pipeline.py:271-293`).
- Impact: dead-weight complexity for the default path; CR-001 catalog collision remains exploitable on legacy; KP failures are opaque (`kp_fill_failed` only).
- Fix guidance: rewrite orchestration around composer only; quarantine or delete legacy behind a clearly owned adapter if still needed for eval; move KP assembly to a dedicated application service with typed errors.

### I-007 — Dropped-value accounting and vote merge are incomplete / opaque

- Severity: **IMPORTANT**
- Criterion: **RC-6 Error handling and logging**, **RC-7 Quality**
- Evidence: several fields take `_fact(...)[0]` and discard the dropped count (`steps.py:332-347`); majority merge skips structured fields then re-dumps JSON for comparison (`:395-418`); repair/schema failure still collapses to `StepError("provider_unavailable")` (`:36-38, 86-87`) — same signal noted in CR-001 I-005 for LLM layer.
- Impact: `StepMeta.dropped_values` under-reports; operators cannot tell coerce loss from provider outage; vote merge is hard to reason about.
- Fix guidance: normalizer returns `(value, dropped)` uniformly; distinct validation vs transport errors; document majority rules or replace with single-call profile if votes unused in prod.

### I-008 — Residual product hardcoding in profile / legacy paths (rewrite driver)

- Severity: **IMPORTANT** (product CRITICAL already filed as CR-001 **C-003** / EST-002 — not double-counted)
- Criterion: **RC-7 Quality**; cross-ref **RC-3**
- Evidence: fallback signal sets when config lists empty (`profile_rules.py:357-362, 398-403`); hard-coded latency rank order (`:420-427`); `code_added_blocks` item key lists in Python (`:514-545`); full legacy normalize preference tables in code (`normalize_items.py`). Composer side already externalizes many caps in `normalize_policy.yaml`.
- Impact: two sources of truth; “config-driven estimation” is only partially true; incremental moves will keep missing edges.
- Fix guidance: treat EST-002 as part of the **module rewrite**, not a drive-by edit of `normalize_items.py`.

## NICE-TO-HAVE

### N-009 — Parallel legacy item order still nondeterministic

- Criterion: **RC-8**; same as CR-001 N-011
- Evidence: `as_completed` append order (`pipeline.py:405-417`).
- Fix: index-stable collection if legacy retained for any eval.

### N-010 — Duplicated JSON repair vs assistant pipeline

- Criterion: **RC-8**; same spirit as CR-001 N-010
- Evidence: `steps.py:58-88` vs assistant parse/repair.
- Fix: shared structured-call helper outside domain policy.

### N-011 — `type: ignore` and silent coerce branches hide schema debt

- Evidence: multiple `# type: ignore[arg-type]` in `steps.py` after manual dict shaping; LLM wrappers use `extra="ignore"` (`schemas.py:227+`).
- Fix: tighten LLM DTOs and drop ignores in the rewrite.

### N-012 — Package export surface underspecifies composer types

- Evidence: `__all__` re-exports pipeline/config/result only (`__init__.py`); `UnitPlanEntry` re-exported from `pipeline` oddly (`pipeline.py:564-565`).
- Fix: clean public package API after rewrite.

## Positive observations

- EST-001-shaped input prep exists: answers redacted and size-capped before LLM (`input_prep.py`).
- Composer path and `NormalizePolicyCfg` / `normalize_policy.yaml` show the intended direction (policy in config, pure compose).
- Schemas are strict (`extra="forbid"`) on domain models; config models are frozen.
- Metadata logging for steps avoids dumping TZ text (`pipeline.py:529-540`).
- Contract clearly marks blocks/items LLM as deprecated mainline — rewrite can delete rather than polish.

## Open CR-001 residuals (not counted again)

| ID | Topic | Still visible in tree? |
|---|---|---|
| C-001 / EST-001 | Answer redaction | Mitigated by `input_prep.py` (verify tests remain green) |
| C-002 / PRICE-001 | Catalog key collision + `catalog_by_key` | Yes — duplicate `email_send` in `catalog.yaml`; lossy map still used on legacy |
| C-003 / EST-002 | Hard-coded normalization / code-added policy | Yes — especially `normalize_items.py` + parts of `profile_rules.py` |

## Remediation backlog

Quality/architecture rewrite tickets: [`fix_cr002_estimator_quality.md`](fix_cr002_estimator_quality.md). Prefer a planned module rewrite over piecemeal patches inside `steps.py`.

## Recommended next step

1. Owner keeps CR-002 + fix ticket as the hygiene RCA record.
2. Planner scopes estimator rewrite (composer-only) consuming `fix_cr002_estimator_quality.md` + remaining CR-001 estimator CRITICAL tickets.
3. Do **not** invest in large incremental cleanups of `normalize_profile_facts` / legacy `normalize_items` unless blocking a release.
