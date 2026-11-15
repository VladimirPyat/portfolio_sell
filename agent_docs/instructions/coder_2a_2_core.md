# Coder instructions — Stage 2a, part 2: estimator core (config, profile, blocks, items, stack, scoring, CLI)

**Role:** @Coder · **Run order:** `coder_2a_1_research.md` → **this file** → `coder_2a_3_data.md` → @Tester `tester_2a.md`
**Plan:** `agent_docs/plans/stage_2a.md` (§4 pipeline, §5 decisions, §6 config, §7 exit)
**Contracts (binding):** `project_profile.md`, `scoring.md`, `estimate_pipeline.md`, `llm_layer.md`, `guard.md`
**Rules:** `pd-boundary.mdc`, `llm-wrapper-design.mdc`, `paths-access.mdc` (+ draft row `config/estimator/`, owner ✅), `tooling.mdc`, `command-execution.mdc`, `documentation.mdc`, backend coding / linting rules

**Run Mode:** default allowlist + sandbox. No installs, no network, no live LLM calls (live smoke is @Tester's with escalation). If `stack_catalog.yaml` from part 1 is still `draft`, use it as is — the rules engine does not depend on owner approval of its content.

**Hard rules**
- No new dependencies (stdlib + installed pydantic / pyyaml / openai). `pyproject.toml`: only add `estimator`, `pricing`, `analogs` to `[tool.mypy] packages`.
- `src/` never imports `dev/`, `tests/`, `scripts/`. `docs/output.csv` is not read by anything in `src/`.
- The LLM never produces hours, coefficients or ₽: schemas have no such fields; extra fields are rejected / dropped.
- No ТЗ text, evidence quotes or LLM bodies in logs — metadata only (step, model, prompt version, tokens, latency, counts, codes).
- Prompts contain **no** rows / quotes from `docs/output.csv`; few-shot examples are short synthetic ТЗ written by you.
- Do not edit `tests/` (Tester). Keep everything injectable: config dir, LLM factory (`ChatModel` protocol), clock, executor size.
- Never open or create any `.env`.

---

## Acceptance criteria

1. Config files below exist, load through typed pydantic models (`extra="forbid"`), and fail fast with `AppConfigError` naming the file + key on bad values; cross-checks: every `stack_catalog` / `questions` / `blocks` key references existing catalog items, block kinds and profile values.
2. `estimator.estimate(tz_text, *, policy=None, answers=None, deps)` runs steps 0–7a of `estimate_pipeline.md` and returns `EstimateResult`; `decline` path stops after step 2 with a fixed reason key.
3. `pricing` reproduces the worked examples of `scoring.md` (A ≈ 144 h / 216 000 ₽ / 7 weeks; B ≈ 119 h / 179 000 ₽ / 6 weeks at seed values) — verify in a scratch script under `data/tmp/` (ignored), Tester writes the real tests.
4. Sensitivity produces questions only above `questions.min_price_impact`, sorted by impact, capped by `max_per_round`; `defer_in_kp` → `open_questions[]`.
5. CLI `estimate` works end-to-end with an injected fake LLM (scratch check) and with the real provider when run by Tester (`required_permissions: all`).
6. `scripts/dev/check.sh` green; manuals updated (§9); progress line `READY_FOR_TEST (part 2)` with deviations.

---

## 1. Config

### 1.1 `config/app.yaml` — new `estimate` section in **both** profiles
```yaml
  estimate:
    clarification_policy: ask_now   # ask_now | defer_in_kp
    output_format: html_blank       # html_blank | plain_text (used from S2b)
    max_clarification_rounds: 1
    max_tz_chars: 12000
    max_parallel_items: 6
    votes: 1                        # 1 | 3 (majority per profile fact; 3 = experiment)
    config_dir: config              # where estimator / pricing / analogs YAMLs live (tests inject a temp dir)
```
Typed in `core.settings` like the S1 sections (frozen, validated: literals, `>= 1`, `votes in {1, 3}`).

### 1.2 `config/estimator/` (new folder — add to `manuals/architecture.md` tree)
- `profile.yaml` — `version`; `task_types: {key: {family, title_ru, corpus_based: bool, default_latency}}`; enum vocabularies for every fact in `project_profile.md` §LLM output; signal maps: `pd_signals → ordinary | sensitive`, `accuracy_signals → high | critical`, `latency_signals → tier`, `load_signals → minimum load level`; thresholds `load_tiny_max: 100`, `load_medium_max: 10000`; `defaults` for every field that can be `unknown`; `allowed_languages: [python, js_ts]`; GPU rule `{needs_gpu_stack_keys: [...], min_load: medium}`; `rich_ui_min_signals: 1`.
- `questions.yaml` — `min_price_impact: 0.10`, `max_per_round: 40`; `fields: {field: {alternatives: [...], text_ru: "..."}}` for profile fields that change hours (`corpus_size`, `pd_level`, `load_level`, `accuracy_tier`, `latency_tier`, `interface_final`, `deploy_explicit`, `labeled_data`); `volume_params: {param: text_ru}` (`n_fields`, `n_classes`, `n_agents`, `n_tools`, `n_sites`, `n_docs`, `n_categories`, `n_filters`, `n_examples`).
- `blocks.yaml` — LLM-decidable block kinds with `title_ru` + `description` (for the step-3 prompt); `code_added: [quality, pd_measures, deployment]`.
- `stack_catalog.yaml` — from part 1 (schema in `coder_2a_1_research.md` §2).

### 1.3 `config/pricing/`
- `catalog.yaml` — items per `scoring.md` §Catalog item shape with **all seed values** of the contract table; knowledge items carry `profile_link: {field: corpus_size, value: tiny}` (etc.) so sensitivity can swap them; `added_by: llm | code`.
- `rates.yaml` — `rate: 1500`, `k_agent: 0.6`, `min_project_price: 30000`, `test_share: {standard: 0.10, high: 0.20, critical: 0.35}`, `fix_share: 0.10`, `pre_contract: {base: 8, per_block: 2}`, `buffer: 1.2`, `hours_per_week: 20`, `hours_per_day: 3`, `adds` (key → `{add, scope: [block kinds], items?: [item keys]}` per `scoring.md` table), `cap: 2.5`, `primary: effort`, `rounding` (hours 0.1, price 1000, weeks 1, min weeks 1); a `changelog:` list for calibration edits.

### 1.4 `config/analogs/analogs.yaml`
`index_path: data/analogs/index.jsonl`, `top_k: 15`, `family_fallback: true`, `selfcheck: {max_ratio: 1.5, min_responses: 10}`.

## 2. LLM tasks — `config/llm/` + `src/llm/prompts/`

| Task YAML | Model | temperature | max_tokens | timeout_s | response_format | Prompt |
|---|---|---|---|---|---|---|
| `estimate_profile.yaml` | `qwen-plus` | 0 | 2000 | 90 | json_object | `estimate_profile_v1.md` |
| `estimate_blocks.yaml` | `qwen-plus` | 0 | 800 | 60 | json_object | `estimate_blocks_v1.md` |
| `estimate_items.yaml` | `qwen-flash` | 0 | 1000 | 60 | json_object | `estimate_items_v1.md` |
| `estimate_prelabel.yaml` | `qwen-plus` (owner may switch to a stronger reserve) | 0 | 2000 | 120 | json_object | `estimate_profile_v1.md` (same schema; document if you split it) |

Prompt requirements (Russian ТЗ, English or Russian instructions — your choice, consistent):
- Vocabularies are injected via `prompt_vars` from config (`{task_types}`, `{facts_schema}`, `{block_kinds}`, `{catalog_slice}`, `{reasons}`), never duplicated by hand in the prompt.
- Profile: every fact `{value, confidence, evidence}`; `unknown` when the ТЗ is silent; evidence ≤ 200 chars quoted from the ТЗ; explicit hints for the known traps (RAG on a few files; «запись к врачу» → healthcare; «сеть …» → chain_branches; voice dialog vs transcription; required language vs mentioned system).
- Blocks: choose only from `{block_kinds}`; short `purpose_ru`; do not add code-added kinds.
- Items: only keys of the given slice; volumes as `[min, max]` integers with `volume_source`; reasons from the allowed list; no hours, no money, no stack names.
- 2–3 short synthetic few-shots per prompt.

## 3. `src/estimator/` (new package)

| Module | Content |
|---|---|
| `config.py` | load + validate `config/estimator/*.yaml`, `config/pricing/*.yaml`, `config/analogs/analogs.yaml` into one frozen `EstimatorConfig`; cross-reference checks (§AC 1) |
| `schemas.py` | pydantic: `Fact[T]`, `ProfileFacts`, `ProfileDerived`, `Profile`, `BlockPlan`, `WorkItem`, `StackChoice`, `Question`, `EstimateResult` (shapes per contracts) |
| `profile_rules.py` | pure functions: gate, `pd_level`, `load_level`, `deployment` (+ on-prem option for high load), `accuracy_tier`, `latency_tier`, `interface_final`, `retrieval_size`, client-tech verdicts, assumptions, flags |
| `steps.py` | LLM steps 1 / 3 / 4: build messages, call `ChatModel.chat_messages(..., json_mode=True, prompt_vars=…)`, parse, validate against config vocabularies (drop unknown values, count them), one repair message on schema failure, then `LlmUnavailable` → `provider_unavailable`; `votes = 3` → majority per fact (ties → first run) |
| `stack_rules.py` | match `stack_catalog` entries (first match, `when` AND / any-of), ≤ 2 options; client-tech verdicts |
| `pipeline.py` | `estimate(...)`: guard redaction + size cap (`estimate.max_tz_chars` → error code `too_long`), steps in order, code-added blocks (`deployment` always unless `inside_client_system`; `quality` by accuracy; `pd_measures` by PD level), step 4 in a `ThreadPoolExecutor(max_workers=max_parallel_items)`, any step-4 failure fails the whole estimate, then `pricing` + `analogs` + sensitivity; `answers` (list of `{question_key, answer_text}`) appended to the ТЗ for step 1 when given; `meta` per step (model, prompt version, tokens, latency) |
| `__init__.py` | exports `estimate`, `EstimateResult`, `EstimatorDeps` (`llm_factory`, `config`, `clock`, `analogs_index`) |

Decline texts: reason keys only in `EstimateResult` (`not_ai`, `stack_not_supported`, `illegal`, `other`); Russian copy arrives with the КП in S2b.

## 4. `src/pricing/` (new package)

| Module | Content |
|---|---|
| `formulas.py` | item hours for shapes `base / per_unit / units_included`, `segments`, `tiers`, `manual`; ranges → `[min, max]` |
| `adds.py` | `k_item` from LLM reasons + profile modifiers filtered by scope; cap |
| `score.py` | `score(profile, blocks, items, rates, catalog) → Estimate` per `scoring.md` §Formula (dev, test, pre-contract, fixes, total, price with min, timeline, weeks, days, rounding, `basis[]` rule ids) |
| `sensitivity.py` | re-score with alternative profile values (code steps only: rules → code-added blocks → linked item swap → score) and with volume range ends; impact = |Δprice| / price_mid; questions per `questions.yaml` |
| `selfcheck.py` | ratios vs analog aggregates, `review_flag: above_market`; `primary = analogs` mode |

Pure functions, no I/O except through passed config objects.

## 5. `src/analogs/` (new package)

- `index.py`: load `index.jsonl` (fields only `id, ai_scope, category, family, tags[], budget_max, timeline_max_days, responses`); missing file → empty index + startup warning (estimate still works, `confidence = low`).
- `lookup.py`: `lookup(category, family, tags) → {n_similar, median_budget_max, median_days_max, responses_total, confidence}` — same category, else family (if enabled); Jaccard rank; top-K; `confidence`: `high` ≥ 8 similar with ≥ 50 responses total, `medium` ≥ 3, else `low` (thresholds in `analogs.yaml`).
- Never returns ids, titles or text to callers outside `dev/`.

## 6. CLI — `dev/eval/` (package; part 3 adds more subcommands)

`PYTHONPATH=src uv run --locked python -m dev.eval estimate --tz <file.txt> [--policy defer_in_kp] [--answers <file.json>] [--out <file.json>]`
- Reads the ТЗ file, runs `estimate`, prints a short Russian summary (gate, primary type, derived fields, blocks with hours, stack options, price, weeks, questions with impact %) and writes full `EstimateResult` JSON to `--out` (default: stdout only).
- If `PYTHONPATH=src` is awkward, add a thin wrapper `scripts/estimator/estimate.sh` (sources `env.sh`); document whichever you choose.

## 7. Logging

One metadata line per step (`estimate_step`: step, model, prompt_version, tokens, latency_ms, dropped_values, repair_used) and one per estimate (`estimate_done`: status, n_blocks, n_items, total_h, price, weeks, n_questions, flags). Never ТЗ text, evidence, item evidence, client-tech names.

## 8. Edge cases to handle

Empty / too long ТЗ; LLM returns unknown block kinds / item keys / reasons (dropped, counted); block without valid items (`unmatched_block`, 0 h); `manual` items (`manual_review` flag); all items invalid (`empty_estimate`, min price, `confidence = low`); `rich_web_app` without signals (downgrade + flag); `retrieval_size = tiny` with client «RAG» (alternative verdict); required non-Python / TS language (decline `stack_not_supported`); `tiny` load never yields `on_prem_gpu`; analog index absent.

## 9. Docs

- `manuals/architecture.md`: estimator section (pipeline, packages, config files, data flow, what the LLM may / may not output), «Структура проекта» tree with `config/estimator/`, `src/estimator/`, `src/pricing/`, `src/analogs/`, `dev/eval/`.
- `manuals/configuration_guide.md`: `estimate` section keys; every file of `config/estimator/`, `config/pricing/`, `config/analogs/`; how the owner changes rate / `k_agent` / catalog norms (with the `changelog:` convention).
- `manuals/quickstart.md`: CLI `estimate` command (offline needs a key → note that live runs need the provider key and network).
- `manuals/index.md`: links updated.

## 10. Verification

```bash
source scripts/dev/env.sh
scripts/dev/check.sh
```
Scratch checks (fake LLM; files under `data/tmp/estimator_smoke/`, ignored): worked examples A / B; decline path; RAG trap; sensitivity output; CLI with a fake factory. Append `READY_FOR_TEST (part 2)` to `agent_docs/progress/stage_2a.md` with deviations.
