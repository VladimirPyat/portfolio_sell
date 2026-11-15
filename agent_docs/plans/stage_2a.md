# Stage 2a — estimator core (profile → blocks → items → stack → scoring) + eval / calibration

Status: INSTRUCTIONS_READY · Updated: 2026-11-01 · Phase A ✅ by owner (answers §11)
Instructions (run order): `instructions/coder_2a_1_research.md` → (owner reviews stack catalog) → `coder_2a_2_core.md` → `coder_2a_3_data.md` (live batch: index + prelabel) → owner checks `labels_review.csv` → `tester_2a.md`. Masterplan changes: `drafts/masterplan_v1_5_delta.md`; rule draft: `drafts/cursor_rules/rules/paths-access.mdc` (`config/estimator/`).
Frame: masterplan v1.4 row S2, re-cut with the owner (dialog 2026-11-01) into **S2a** (this plan) and **S2b** (API / SSE, answer round, writer, КП). Masterplan deltas → §10 (Architect / owner applies).
Contracts: `project_profile.md` (new), `scoring.md` (new), `estimate_pipeline.md` — all `REFINED in stage 2a`. Discussion drafts (superseded): `drafts/stage_2a_profile_fields.md`, `drafts/stage_2a_scoring.md`, `drafts/stage_2a_agent_architecture.md`.

## 1. Goal

A ТЗ estimator whose output is **stable and proportional**. The reference project (`/work/ai_price_count`, RO) produced large free-text КП in one pass and was unstable: React fronts for trivial tasks, missing PD warnings. S2a replaces free text with:
- an LLM that only extracts facts from closed lists (with evidence) and decomposes the ТЗ into catalog blocks and work items;
- code that derives deployment / PD / accuracy / latency, picks the stack by rules, computes hours → price → weeks, and asks only questions that move the price.

S2a is offline-runnable through a CLI and validated on 50–60 AI tasks from the freelance base (`docs/output.csv`, confidential). The client-facing part (API, widget, КП) is S2b.

## 2. Baseline (after S1)

| Area | State |
|---|---|
| `core` | `Settings` + `config/app.yaml` profiles; `estimate_limit_per_day` (1; `0` = unlimited) not used yet |
| `llm` | `LlmClient.chat_messages(messages, json_mode, prompt_vars)`, task YAMLs, versioned prompts, `LazyTaskClient`, retries / `timeout_s`; Qwen flash + plus registered |
| `guard` | redaction, size caps, daily limiter (incl. `estimate` hook) |
| `api` / `assistant` / `kb` | S1 chat; widget «Оценить ТЗ» = client-side stub |
| `estimator`, `pricing`, `analogs`, `proposal` | not created |
| `dev/` | `site_check` only; `dev/eval`, `dev/analogs_build` listed in `Project folders`, not created |
| data | `docs/output.csv`: 328 rows (05–08.2026), 269 with bids; bid min junk in 77 rows; median max / min ×10; days min = 1 in 226 / 265; `skills` empty |
| tests | 377 offline green |

## 3. Scope

### In
| Module | Deliverable |
|---|---|
| research (first task) | `agent_docs/drafts/stack_research_2026.md`: per block kind / item — current libraries / services (2026), when each fits (load, PD, deployment, latency, accuracy), proportionality notes; owner review → stack catalog |
| config | `config/estimator/` (**new folder, owner ✅ needed**, §11): `profile.yaml` (vocabularies, defaults, derivation rules, thresholds), `questions.yaml` (templates, `min_price_impact`, `max_per_round`), `blocks.yaml` (block kinds + descriptions for step 3), `stack_catalog.yaml`; `config/pricing/catalog.yaml`, `config/pricing/rates.yaml`; `config/analogs/analogs.yaml` (K, filters, self-check thresholds); `config/app.yaml` section `estimate` (both profiles); task YAMLs `estimate_profile`, `estimate_blocks`, `estimate_items`, `estimate_prelabel` |
| `llm` | prompts `estimate_profile_v1.md`, `estimate_blocks_v1.md`, `estimate_items_v1.md`, `estimate_prelabel_v1.md` (or prelabel reuses profile with a stronger model — Coder's choice, documented) |
| `estimator` (new pkg) | schemas; profile validation + rules; block / item steps (parallel); stack rules; pipeline `estimate(tz, policy, answers=None) → EstimateResult`; no HTTP |
| `pricing` (new pkg) | catalog loader + formula shapes; adds; overheads; price / weeks / days; sensitivity → questions; self-check ratios |
| `analogs` (new pkg) | runtime lookup over the built index (aggregates only) |
| `dev/analogs_build` | CSV → profile per row (live LLM) → index in `data/analogs/` (no text fields) + build report |
| `dev/eval` | sample selection (50–60 AI tasks, stratified by category); pre-label run → owner-correction file; estimator runs (3× per task) → report: profile accuracy, PD recall, false positives, stability, band share per task / category / block family; estimate CLI for a single ТЗ file |
| tests | offline unit / integration with mocked LLM; live smoke (one ТЗ end-to-end); eval runs are dev scripts, not pytest |
| docs | `manuals/architecture.md` (estimator section + tree), `configuration_guide.md` (new config files), `quickstart.md` (CLI + eval commands), `manuals/index.md` |

### Out (→ S2b or later)
`POST /estimate`, SSE, answer round wiring (7b), widget estimator UI, writer step, КП HTML / plain text, jinja2 install, judge; web search (drift job later); per-family `k_agent`; CRM / S4 parser.

## 4. Pipeline (one estimate)

```text
redacted ТЗ (guard)
 1  estimate_profile (LLM, plus)        → facts {value, confidence, evidence}
 2  profile rules (code)                → derived: gate, pd_level, load, deployment, accuracy, latency,
                                          interface_final, retrieval_size, client-tech verdicts, assumptions
    gate = decline                      → status declined (fixed reason), stop
 3  estimate_blocks (LLM, plus)         → [{kind, purpose_ru}]  (+ code adds deployment / quality / pd_measures)
 4  estimate_items × blocks (LLM, flash, parallel, catalog slice) → items {key, volume range, reasons, evidence}
 5  stack rules (code)                  → per block 1 option or «либо / либо»
 6  scoring (code)                      → hours / price / weeks / days per scoring.md
 7  analog self-check (code)            → internal review flags
 7a sensitivity (code)                  → questions (impact ≥ 10 %, cap 40) + defaults; defer_in_kp → open_questions
```

## 5. Key decisions (owner dialog 2026-11-01)

1. **Facts from the LLM, conclusions from code.** Every fact has `confidence` + `evidence`; derived fields are config rules. Temperature 0, closed vocabularies, schema validation, one repair.
2. **Task-type taxonomy** replaces «ИИ-ассистент / анализ текста» (17 types + `other_ai`); refined after the sample run.
3. **Gate:** only AI applications in **Python / TypeScript**. No AI → «не наш профиль» + lead form, no price. Explicit requirement to develop in another language → `out_of_scope / stack_not_supported`; API integration with a client system in another language stays in scope. `ai_partial` → estimate + honest «можно проще» notes.
4. **Deployment:** cloud by default; `ordinary` PD → `ru_cloud`; `sensitive` / biometrics / high load / explicit → on-prem option; GPU only with on-prem **and** real model load — never for a few requests a day.
5. **Latency:** realtime by modality (voice ≤ ~1 s; vision by fps / stream); interactive = continuous dialog, median ≤ 3–5 s; `streamed_long` = long output without constant dialog, streaming, > 5 s OK; batch where accuracy beats speed.
6. **Accuracy tier** drives test share and adds `quality` items (eval set, multi-model cross-check, human-in-the-loop).
7. **RAG trap:** «RAG» on a handful of small files → in-prompt context, no vector DB; large corpus → LlamaIndex + Qdrant.
8. **Stack = deterministic rules** over profile + items from an owner-reviewed catalog built from research (own projects, examples, 2026 libraries). Proportional, not perfect. Search off in S2a; later drift report.
9. **Smeta scoring** (`scoring.md`): per-item complexity adds by block scope (realtime voice bot with trivial logic → only voice items get the add), additive with cap; `k_agent` 0.6; rate 1500 ₽/h; pre-contract (ТЗ + agreement) and fixes billed but outside the timeline; buffer 1.2; 20 h/week; 3 h = 1 day for validation.
10. **Questions only for price-moving gaps**, computed by code after the full estimate (impact ≥ 10 %); cap 40 in config; leftovers → «до начала разработки нужно уточнить» with default + price effect. Never ask what does not change hours (e.g. RU vs Chinese models).
11. **Analogs = self-check**: `budget_max` / `timeline_max_days` medians of similar projects; `pricing.primary: effort | analogs` switch kept for an early period.
12. **Models:** profile + blocks on `qwen-plus`, items on `qwen-flash` (plus as experiment), prelabel on the strongest available; per-task YAML.
13. **Calibration is an owner decision** from the eval report (no auto-fit): mostly above band → lower rate / `k_agent`; skew in a category / block family → fix that family's norms.

## 6. Config (start values; key names may be refined by @Coder in the instruction)

| Key | Start | Where |
|---|---|---|
| `estimate.clarification_policy` / `output_format` / `max_clarification_rounds` | `ask_now` / `html_blank` / 1 | `config/app.yaml` (S2a uses policy only) |
| `estimate.max_tz_chars` | 12 000 | `config/app.yaml` |
| `estimate.max_parallel_items` | 6 | `config/app.yaml` |
| `estimate.votes` | 1 | `config/app.yaml` |
| `rate` / `k_agent` / `min_project_price` | 1500 / 0.6 / 30 000 | `config/pricing/rates.yaml` |
| `test_share` / `fix_share` / `pre_contract` | 0.10·0.20·0.35 / 0.10 / 8 + 2·n | `rates.yaml` |
| `buffer` / `hours_per_week` / `hours_per_day` | 1.2 / 20 / 3 | `rates.yaml` |
| `adds` / `cap` | `scoring.md` table / 2.5 | `rates.yaml` |
| `primary` | `effort` | `rates.yaml` |
| `selfcheck.max_ratio` / `min_responses` / `top_k` | 1.5 / 10 / 15 | `config/analogs/analogs.yaml` |
| `questions.min_price_impact` / `max_per_round` | 0.10 / 40 | `config/estimator/questions.yaml` |
| load thresholds | 100 / 10 000 req/day | `config/estimator/profile.yaml` |

## 7. Exit criteria

| # | Criterion | How |
|---|---|---|
| 1 | Offline gates green | `scripts/dev/check.sh` (rules, scoring formulas incl. worked examples A / B, sensitivity, stack rules, validation, mocked pipeline, CLI) |
| 2 | Stack catalog reviewed | research note + `stack_catalog.yaml`, owner ✅ |
| 3 | Analog index built | build report: rows, excluded, per-category counts; index has no text fields (test) |
| 4 | Eval sample labelled | 50–60 AI tasks, pre-labelled, owner-corrected (ignored folder) |
| 5 | Profile quality on the sample | `pd_level` recall ≈ 100 %; zero `rich_web_app` / `on_prem_gpu` false positives on simple tasks; accuracy on `primary` / `deployment` / `accuracy_tier` / `latency_tier` / `interface_final` reported (target ≥ 80 %, owner judges) |
| 6 | Stability | 3 runs per task: hours max / min ≤ 1.25 and same derived profile for ≥ 90 % of tasks |
| 7 | Band share after owner calibration | price ∈ [0.5, 1.1] × `budget_max` for ≥ 60 %, days ∈ [0.5, 1.1] × `timeline_max_days` for ≥ 50 % (before min price); report by category / block family |
| 8 | Live smoke | one ТЗ end-to-end through the CLI with the real provider |
| 9 | No disclosure | tests: no CSV text fields in index / runtime prompts; no ₽ / hours accepted from LLM output |

Owner signs off on the eval report (criteria 5–7 may be consciously accepted with tickets).

## 8. Eval and calibration procedure

1. `dev/eval` selects 50–60 rows (AI tasks per a quick prelabel, stratified by category, bids with ≥ 3 responses preferred) → `data/eval/work/estimator/sample.jsonl` (ignored; CSV text never in git).
2. Pre-label with the strongest model → `labels_prelabel.jsonl`; owner corrects key fields in a simple editable file (`labels_owner.jsonl` / CSV — format in the instruction) → frozen.
3. Run estimator 3× per task (`defer_in_kp`) → `data/eval/results/estimator/<run>/` (ignored).
4. Report (markdown, aggregates + per-task ids, no description text): profile accuracy, PD recall, false positives, stability, ratios vs `budget_max` / `timeline_max_days`, per category / block family.
5. Owner decides config changes (rate, `k_agent`, norms); re-run; report stored per run.

Network: live LLM steps (index build, prelabel, eval runs, live smoke) are batched scripts run with `required_permissions: ["all"]` (as in S1) or by the owner in his terminal.

## 9. Phase B — proposed instruction set (after ✅)

1. `coder_2a_1_research.md` — stack research note + draft `stack_catalog.yaml` (web search via agent tools; owner review gate).
2. `coder_2a_2_core.md` — config files, `estimator`, `pricing`, `analogs` lookup, prompts, CLI, offline tests, manuals.
3. `coder_2a_3_data.md` — `dev/analogs_build`, `dev/eval` (sample, prelabel, runs, report); owner labelling step.
4. `tester_2a.md` — offline review + live smoke + eval run verification, report.

## 10. Masterplan deltas (for Architect / owner)

- §3 Stages: S2 → **S2a** (estimator core: profile, blocks, items, stack rules, scoring, analog self-check, CLI, eval + calibration on 50–60 base tasks) and **S2b** (`POST /estimate` + SSE, answer round, writer slots, КП HTML + plain text, widget, 1 estimate / IP / day, jinja2). S2 exit «classifier ≥ baseline; judge ≥ threshold» → S2a exit = §7 (profile quality, stability, band share); judge optional for writer texts in S2b.
- D-006 refined: LLM → catalog work items (keys, volume ranges, reasons); code → hours via catalog with per-item adds and `k_agent`; price at one rate; timeline excludes pre-contract and fixes.
- D-010: search off in S2a; later a dev drift job (search vs stack catalog) as a signal to the owner.
- D-017: category = profile `primary` task type; tags = profile facts; index built by the same profile step; analogs are a self-check (`pricing.primary` switch).
- D-020 / D-021: clarification = price-sensitivity questions after the full estimate; cap in config; round cap 1 kept.
- New decisions: profile principle (facts LLM / conclusions code); target gate (AI + Python / TypeScript); deployment / GPU proportionality rule; validation band 50–110 % of `budget_max` / `timeline_max_days`.
- §5: jinja2 → S2b. §6: `config/estimator/` row (if ✅). §8: S2 risks → profile labelling effort, catalog seed hours, bid data quality (only max usable).

## 11. Questions for owner ✅ (Phase A)

1. **New folder `config/estimator/`** (profile, questions, blocks, stack catalog; tracked, no secrets; writer @Coder) — or put these files into `config/pricing/` / `config/analogs/` instead?
2. **Stage split + exit criteria** §7 and masterplan deltas §10 — OK to proceed while the masterplan update is pending (as in S1)?
3. **Owner labelling:** ~50–60 tasks × key profile fields (primary type, PD level, deployment, accuracy, latency, interface) — OK as a step between `coder_2a_3` and `tester_2a`?
4. **Min project price:** one value 30 000 ₽ to start?
5. **No new dependencies in S2a** (stdlib + installed pydantic / pyyaml / openai); jinja2 installed in S2b — OK?

**Owner answers (2026-11-01):** 1 — new folder `config/estimator/` ✅ (row in the `paths-access` draft); 2 — Planner writes the masterplan change list (`drafts/masterplan_v1_5_delta.md`), applied in the process; work proceeds meanwhile; 3 — agents prepare and pre-label the sample (`coder_2a_3` live batch, strongest model), owner checks `labels_review.csv`; 4 — min project price 30 000 ₽; 5 — jinja2 in S2b ✅.

## 12. Owner answers (dialog 2026-11-01)

Deterministic profile first, then estimate; stack from history + research, LLM never invents it; graph of mandatory fields → questions; search off now, drift signal later; КП = slots + short LLM texts; non-AI → not our profile; eval on CSV tasks with LLM prelabel + owner correction; jinja2 ✅ (S2b); stack catalog «proportional, not perfect» (no GPU for a few voice messages a day); analogs = self-check, early-period switch to base-driven estimate; rate 1500 ₽/h, min 25–30k; effort = average owner hours (agents write code); timeline = hours / 20 h/week × 1.2 without pre-contract and fixes; 3 h = 1 day; task-type list ✅ (refine after real runs); ordinary PD → RU cloud; complexity by code; questions only price-moving, cap 30–50; other language explicitly required → out of scope (Python + TypeScript only); latency definitions per §5.5; per-item coefficients (smeta), owner seed `docs/scoring_plan.md`; validation 50–110 % of max price / max days on 50–60 tasks, calibration by owner.
