# Test report — Stage 2a (estimator core + eval)

Tester: @Tester · 2026-11-02 · Spec: `instructions/tester_2a.md`, `plans/stage_2a.md` §7–§8 · Start: `READY_FOR_TEST (part 2)` · Labels: **prelabel-accepted** via `review-import` (empty `*_owner` = accept `_pre`; pending owner correction).

## Verdict: **TEST_FAIL**

Offline gates and live smoke are green; disclosure tests pass; rich-UI / GPU false positives are zero. Eval fails exit criteria **#5** (PD recall miss on `sample_id=19`) and **#6** (stability ≪ 90% / hours span ≪ 90%). Criterion **#7** (band share) is reported for owner calibration — currently far below targets (prices systematically above freelance `budget_max`).

| # | Criterion | Result |
|---|---|---|
| 1 | Offline `check.sh` | **PASS** |
| 2 | Stack catalog reviewed | **PENDING owner** (research draft, 74 entries) |
| 3 | Analog index built | **PASS** (305 rows; no text keys in index) |
| 4 | Eval sample labelled | **PASS with note** — n=55 frozen by prelabel accept; owner may still correct |
| 5 | Profile quality / PD recall / FP | **FAIL** — PD miss `19`; FP rich/GPU = 0; accuracy mixed |
| 6 | Stability (3×) | **FAIL** |
| 7 | Band share | **REPORT** (owner calibration) — not met at seed rates |
| 8 | Live smoke | **PASS** |
| 9 | No disclosure | **PASS** |

---

## Commands and exit codes

| # | Command | Permissions | Exit | Result |
|---|---|---|---|---|
| 1 | `source scripts/dev/env.sh && scripts/dev/check.sh` | sandbox | 0 | ruff ✓, mypy ✓ (75 files), bandit no medium/high, **439 passed**, 21 deselected, site_check OK |
| 2 | `scripts/dev/test_live.sh -rfE` | **`all`** | 0 | **20 passed**, 1 deselected (~56 s); includes `tests/live/test_estimate_smoke.py` |
| 3 | `uv run --locked python -m dev.eval review-import` | `all` | 0 | `frozen=55`, `errors=0` → `labels_frozen.jsonl` |
| 4 | `scripts/estimator/live_batch.sh eval-run` | **`all`** | 0 | `run_id=20261102T202014Z`, ok=155, fail=10, duration_s≈1518; report written |

Permission note: live / eval used `required_permissions: ["all"]` directly (same as S1 — provider key via Settings / env, not readable in sandbox).

---

## Offline tests written (§1)

Paths: `tests/fixtures/estimator/tz/` (F1–F10 synthetic ТЗ), `tests/unit/estimator/`, `tests/unit/pricing/`, `tests/unit/analogs/`, `tests/integration/test_estimate_pipeline.py`, `tests/live/test_estimate_smoke.py`.

Covered: config cross-refs + `estimate` votes; profile thresholds 100/10 000, GPU-never-tiny, gate, PD, RAG trap, rich-UI downgrade, code-added blocks; LLM drop/repair/votes=3; formula shapes + adds scope/cap + realtime voice items only; worked examples A≈144.3 h/216 k₽/7 wk and B≈119.2 h/179 k₽/6 wk; sensitivity cap/sort; stack fallback for every catalog item; analogs load/lookup/missing→low; F1–F10 pipeline; parallel fail; PD redaction before fake LLM; log metadata-only; CLI `--fake-llm` exit codes; no `title`/`description`/`url` in `EstimateResult`.

---

## Live smoke (§2)

Synthetic F7-like ТЗ → `status=estimated`, blocks non-empty, price>0, weeks≥1, item keys ∈ catalog, meta has profile + blocks + items steps. Passed inside `test_live.sh` (20 live tests total).

---

## Eval run (§3) — aggregates only

**Run:** `data/eval/results/estimator/20261102T202014Z/` (`report.md` / `report.json`)  
**Labels:** prelabel-accepted pending owner correction.  
**Tasks:** 55 · **run_rows:** 165 · **provider_errors:** 2

### Profile accuracy (vs frozen labels)

| Field | Accuracy |
|---|---|
| ai_scope | 0.981 |
| primary | 0.962 |
| pd_level | 0.943 |
| deployment | 0.962 |
| accuracy_tier | 0.755 |
| latency_tier | 0.887 |
| interface_final | 0.925 |
| corpus_size | 0.736 |

### PD recall / false positives

- PD recall misses (labelled ≠ `none`, predicted `none`): **`sample_id=19`** (1 miss → not ≈100%).
- False positives `rich_web_app`: **none**
- False positives `on_prem_gpu`: **none**

### Stability (n=52 tasks with enough estimated runs)

| Metric | Share | Target |
|---|---|---|
| identical derived profile | 0.327 | ≥ 0.90 |
| hours max/min ≤ 1.25 | 0.288 | ≥ 0.90 |
| same blocks | 0.423 | — |

Profile-unstable `sample_id`s: 1, 2, 3, 4, 5, 7, 9, 10, 13, 14, 17, 18, 20, 21, 22, 23, 25, 26, 27, 29, 30, 34, 38, 40, 41, 42, 43, 47, 50, 51, 55.

Hours-span fail `sample_id`s: 3, 4, 5, 7, 10, 12, 16, 17, 18, 20, 22, 23, 25, 26, 27, 30, 33, 34, 36, 38, 40, 41, 42, 43, 46, 47, 48, 49, 50, 51, 55.

### Band share (price_mid_raw / budget_max; days_mid / timeline_max_days; before min-price intent via `price_mid_raw`)

| Band | n | in | below | above | median ratio | Target in-band |
|---|---|---|---|---|---|---|
| price | 50 | 8 (16%) | 0 | 42 | 3.10 | ≥ 60% |
| days | 55 | 1 (2%) | 5 | 49 | 3.88 | ≥ 50% |

### By category — price median ratio

| category | median |
|---|---|
| call_analytics | 0.99 |
| face_identification | 0.80 |
| document_processing | 0.93 |
| voice_bot | 1.11 |
| tabular_ml | 1.25 |
| multi_step_agent | 1.45 |
| faq_bot | 2.28 |
| text_generation | 2.79 |
| text_classification | 2.82 |
| info_extraction | 2.69 |
| video_analytics | 5.08 |
| qa_over_docs | 5.26 |
| action_agent | 6.22 |
| matching_search | 7.51 |
| other_ai | 13.90 |
| speech_to_text | 33.70 |
| image_recognition | 39.41 |

### By block family — median hour share

| family | share |
|---|---|
| understanding | 0.330 |
| agent_logic | 0.250 |
| integrations | 0.116 |
| output_channel | 0.106 |
| input_channel | 0.099 |
| knowledge | 0.095 |
| matching | 0.092 |
| overhead | 0.081 |
| ui | 0.069 |

### Questions / cost (summary)

- mean questions/run ≈ 0.64; top keys: `accuracy_tier` (18), `corpus_size` (13)
- config snapshot: rate=1500, k_agent=0.6, min_project_price=30000

---

## Observations for owner calibration

1. **Global inflation:** price median ratio ≈ 3.1× `budget_max`, days ≈ 3.9× — almost all tasks above band (0 below on price). First lever: lower `rate` and/or `k_agent`, then re-run eval.
2. **Family outliers (deflate carefully):** `image_recognition`, `speech_to_text`, `other_ai` look severely inflated vs bids; `understanding` dominates hour share (~33%). Prefer catalog hour cuts in those families over a blind global slash if `call_analytics` / `document_processing` / `face_identification` / `voice_bot` are already near band.
3. **Near-band families:** keep norms for call analytics, document processing, face ID, voice bot when tuning.
4. **Profile fields to watch:** `accuracy_tier` (0.75) and `corpus_size` (0.74) drive sensitivity questions and hour swings; improve prompts / defaults before trusting band after rate change.
5. **Stability:** derived profile identical on only ~33% of tasks across 3 runs — calibration on a single run is noisy; consider `votes=3` for profile in eval or temperature/schema hardening before judging bands.
6. **Labels:** frozen file is **prelabel-accepted**; owner should still review `labels_review.csv` (especially PD on `sample_id=19`) and re-`review-import` if corrected.
7. **Stack catalog:** still research draft — criterion #2 needs explicit owner ✅.

---

## Next step

- Owner: correct labels (esp. PD / accuracy_tier / corpus_size), decide rate/`k_agent`/family hour cuts from the band table, ✅ stack catalog.
- @Coder: after owner decisions — config changelog + optional profile stability fixes; re-run `live_batch.sh eval-run`.
- Re-test: @Tester on new run_id.
