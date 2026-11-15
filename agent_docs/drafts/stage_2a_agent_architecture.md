# Stage 2a — estimator agent architecture (DRAFT for owner discussion)

Status: SUPERSEDED by `contracts/estimate_pipeline.md` + `plans/stage_2a.md` (2026-11-01) — kept as discussion history. Was DRAFT v0.1. Companions: `stage_2a_profile_fields.md`, `stage_2a_scoring.md`. Feeds `contracts/estimate_pipeline.md` (REFINED in S2a) after owner ✅.

## 1. Steps

| # | Step | Who | Model (start) | Output |
|---|---|---|---|---|
| 0 | guard: redaction, size cap | code (S1) | — | redacted ТЗ |
| 1 | `estimate_profile` — gate + task types + facts / signals with evidence | LLM | qwen-plus | profile facts |
| 2 | profile rules: PD level, deployment, accuracy, latency, load; defaults for `unknown`; `no_ai` / `out_of_scope` → stop | code | — | profile |
| 3 | `estimate_blocks` — split into blocks (catalog kinds) with a short purpose each | LLM | qwen-plus | blocks |
| 4 | `estimate_items` — one call **per block**, in parallel, with only that kind's catalog slice: item keys, volume ranges, reasons, evidence | LLM | qwen-flash (plus as experiment) | items |
| 5 | stack rules: per block / item → one option or «либо / либо» with conditions; client-tech verdicts | code | — | stack |
| 6 | scoring: hours, price, weeks, per-block breakdown | code | — | estimate |
| 7 | analog self-check → internal `review_flag` | code | — | flag |
| 7a | price sensitivity → questions only for gaps that move the price ≥ threshold (profile draft «Clarification questions») | code | — | questions + defaults |
| 7b | (`ask_now`, ≤ 1 round) client answers → re-run from step 1 on ТЗ + Q&A; leftovers → «уточнить до начала разработки» | LLM + code | as above | final estimate |
| 8 | (S2b) `estimate_writer` — short slot texts | LLM | qwen-flash | slot texts → Jinja КП / plain text |

S2a ends at step 7a (questions with defaults and price impact; the answer round 7b is wired with the API in S2b) with a CLI (`python -m dev.eval …` / estimator CLI) that prints the structured result; no API, widget, or КП render (S2b).

Code adds blocks the LLM must not decide: `deployment` (always, unless inside the client system), `quality` (accuracy high / critical), `pd_measures` (PD ordinary / sensitive).

## 2. Stability levers

- Temperature 0; JSON schema per step; one repair attempt, then `provider_unavailable`.
- Closed vocabularies everywhere; unknown values dropped by validation; every fact carries an `evidence` quote (or `assumed`).
- Conclusions (deployment, tiers, stack, hours) are code, not LLM.
- Narrow prompts: step 4 sees one block and its catalog slice only.
- Optional self-consistency: config `votes: 1 | 3` for step 1 (majority per field); enable only if the stability metric needs it.
- Metrics (S2a eval): profile field accuracy vs owner-corrected labels; PD recall ≈ 100 %; zero `rich_spa` / `gpu_server` false positives on simple tasks; hours max / min ≤ 1.25 over 3 runs; price / days band share (scoring draft §9).

## 3. Stack — research at dev time, rules at runtime

- Dev-time research (S2a Phase B, first task): agent with web search drafts `stack_research_2026.md` — per block kind / item: current libraries and services (2026), when each fits (load, PD, deployment, latency, accuracy), proportionality notes (no GPU for a few requests a day). Owner reviews.
- Result → stack catalog in config: `{block / item, condition on profile, option(s), one-line rationale key}`.
- Runtime: pure rules → one option or two alternatives with «when». Client-named tech → verdict `accept` / `alternative` / `constraint` by rules (e.g. «RAG» + `corpus_size = tiny` → alternative without vector DB; non-Python language → alternative Python КП + note).
- Later: a scheduled dev job with web search compares fresh results with the catalog → drift report to owner (signal, never auto-change).

## 4. Models

| Task | Start | Why | Experiment |
|---|---|---|---|
| `estimate_profile` | qwen-plus | most errors here cost the most (PD, load, accuracy signals) | flash vs plus on the labelled sample |
| `estimate_blocks` | qwen-plus | decomposition needs reasoning over the whole ТЗ | flash |
| `estimate_items` | qwen-flash | narrow prompt, small catalog slice, parallel calls | plus |
| `estimate_writer` (S2b) | qwen-flash | short constrained texts | — |
| eval pre-labelling (dev only) | strongest available (qwen-plus with thinking or a reserve provider) | label quality; owner corrects | — |

Each task = own YAML in `config/llm/` + versioned prompt (llm-wrapper-design); switching a model is a config change. 1 estimate / IP / day keeps cost negligible.

## 5. Writer (S2b) — reference-based templates

- КП sections follow the reference (`ai_price_count/_data/output_kp`): how we understood the task, solution and stack, stages / blocks with hours-free descriptions, risks and limits, assumptions, questions, price and timeline, infrastructure, CTA to the lead form.
- Code fills everything structural (stack, blocks, price / weeks, assumptions, questions, PD / accuracy warnings from config fragments). LLM writes only: «как поняли задачу» (≤ ~400 chars), one-line purpose per block, one-sentence stack rationale per block. Post-check: no digits with ₽, no forbidden words (D-007), length caps.
- Reference КП texts serve as tone / structure examples in the prompt (short excerpts), not as content.
- `no_ai` → short fixed text «не наш профиль» + lead-form link (no price).

## 6. Open points for Phase A

- New config folder `config/estimator/` (profile vocab, required-field graph, questions, block catalog, stack catalog) vs splitting across `config/pricing/` + `config/analogs/` — needs owner ✅ (paths-access).
- Masterplan deltas: S2 → S2a / S2b; search off in S2a; S2 exit «judge ≥ threshold» replaced by band share + stability + profile accuracy (judge possibly for writer texts in S2b); `pricing.primary` switch.
- Eval sample storage: owner-corrected labels of CSV tasks are confidential → ignored folder (e.g. `data/eval/work/estimator/`), not `data/eval/dataset/` (tracked).
