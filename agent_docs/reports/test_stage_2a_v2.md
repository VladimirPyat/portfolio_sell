# Test report — Stage 2a_v2 Phase 1 (composer + KpDocument + KP judge)

Tester: @Tester · 2026-11-15 · Spec: `instructions/tester_2a_v2.md`, `plans/stage_2a_v2.md` §8–§9 · Start: `READY_FOR_TEST (2a_v2 Phase 1)` · CR: EST-001 mandatory; PRICE-001/EST-002 spirit on units/policy.

## Verdict: **TEST_PASS (Phase 1)**

Offline `check.sh` green; EST-001 proven on answers; composer + KP + judge offline covered; live estimate smoke (composer) and live KP judge on a/b/c runnable with schema-valid scores. **Phase 2 not in scope** (Coder part 3 not shipped).

| # | Criterion (plan §9 Phase 1) | Result |
|---|---|---|
| 1 | Offline `check.sh` | **PASS** — 481 passed, 21 deselected |
| 2 | EST-001 (pd_vectors on answers) | **PASS** |
| 3 | CLI / pipeline → KpDocument + text for a/b/c (composer) | **PASS** (offline canned + live judge path) |
| 4 | Hours/₽ not from LLM; KP text no per-unit hour table | **PASS** |
| 5 | Risks only with signal; empty omits §4 | **PASS** (unit + render) |
| 6 | KP judge offline + live on 3 samples; report written | **PASS** (quality thresholds = owner later) |
| 7 | No new pip deps; assistant paths unbroken | **PASS** (check.sh includes existing assistant tests) |

---

## Commands and exit codes

| # | Command | Permissions | Exit | Result |
|---|---|---|---|---|
| 1 | `source scripts/dev/env.sh && scripts/dev/check.sh` | sandbox | 0 | ruff/mypy/bandit OK; **481 passed**, site_check OK |
| 2 | `uv run --locked pytest tests/live/test_estimate_smoke.py -m live` | `full_network` → fail missing key; **`all`** | 0 | composer live smoke **PASS** (~6 s) |
| 3 | `uv run --locked python -m dev.eval kp-judge --tz-list tests/fixtures/estimator/kp_samples --pipeline composer --run-id phase1_live_20261115_112641` | **`all`** | 0 | n=3; out `data/eval/results/kp_judge/phase1_live_20261115_112641/` |

Permission note: live needs `required_permissions: ["all"]` so provider keys load (sandbox/`full_network` alone → `Missing API key … QWEN_API_KEY`).

---

## Offline coverage (§1)

| Area | Paths / TEST-ID | Notes |
|---|---|---|
| EST-001 | `tests/unit/estimator/test_input_prep.py` | pd_vectors on answers → placeholders in canned LLM msgs + logs; too_many / too_long / empty |
| PRICE-001 / EST-002 spirit | `test_composer.py`, `test_config.py` | duplicate unit keys → `AppConfigError`; YAML remap of `pd_sensitive` changes compose; units keys unique |
| Composer + scoring | `test_composer.py`, `test_score_units.py`, `tests/integration/test_composer_pipeline.py` | skeletons chat_bot / documents_pipeline / image_analysis; gates no_ai + stack; √/anchor monotonicity; R-class; reserve cap; determinism; `term_ru`/`price_ru`; KP no `total_h`/`rate_class` |
| KpDocument + render | `tests/unit/proposal/test_kp_render.py` | golden a/b/c exact match; risk prose / arch_questions validators |
| Risks | `tests/unit/estimator/test_risks.py` | medicine only with signals; empty risks omit §4 |
| Judge offline | `tests/unit/estimator/test_kp_judge_offline.py` | fake-llm CLI on 3 samples; judge prompt = TZ+KP only (no hours/analogs) |
| Product default | integration | `get_settings().estimate.pipeline == composer`; bare `EstimateConfig()` still `legacy` |

Fixtures: `tests/fixtures/estimator/kp_samples/{a,b,c}/` (`tz.md`, `kp.json`, `kp_rendered.txt`); canned scenarios `composer_*` in `canned_llm.py`; shared `pd_vectors.json`.

HITL: `manuals/manual_testing.md` § S2a_v2 filled.

---

## Live smoke (§2)

- Fixture: `tests/fixtures/estimator/tz/f7_multi_agent.txt`
- Result: `estimated`, `pipeline=composer`, non-empty units, price>0, `KpDocument` validates, `kp_text` non-empty, meta has models; KP text without hour dump.
- Permission that worked: **`all`**.

---

## KP judge live (§3)

- Run id: `phase1_live_20261115_112641`
- Samples: a, b, c (all `estimated`, composer)
- Scores present for all 3; comments short; no hour/analog leak in summary rows

| Fixture | project_type (live) | price_ru | clarity | correspondence | missing_items |
|---|---|---|---|---|---|
| a | chat_bot | 162 000 ₽ | 2 | 1 | 4 |
| b | free | 127 000 ₽ | 2 | 1 | 4 |
| c | free | 191 000 ₽ | 2 | 1 | 4 |

Medians: clarity **2**, correspondence **1**, missing_items **4**.  
Phase 1 pass bar = runnable + schema-valid scores (no hard numeric cutoff). Owner judges quality later.

Informational: live classifier mapped b/c → `free` (complex/free path); judge rates correspondence low — likely KP slot texts still generic vs TZ. Not a Phase 1 gate fail.

---

## EST-001 status

**Closed for Phase 1.** Answers pass `prepare_estimate_input` (guard redact + caps) before profile LLM; tests assert pd_vector plaintext never in canned messages or info logs.

---

## Deviations / notes

- `EstimateConfig.pipeline` field default remains **`legacy`** (old fixtures); product default **`composer`** via `config/app.yaml` — both asserted.
- Legacy F1–F10 integration suite kept on bare/legacy config; composer covered by new integration module + extended canned scenarios.
- Phase 2 (clarifications loop + research+search) **not tested** — Coder part 3 not implemented.

---

## Open tickets

None blocking Phase 1. Optional follow-ups (owner / later Coder, not BugFixer CRITICAL):

1. Improve live classify → project_type for samples b/c (less `free`).
2. Richer KP slot/IO text so judge correspondence rises (owner quality bar).

---

## Next step

Owner stage sign-off for Phase 1, or schedule `coder_2a_v2_3_phase2.md` when ready for Phase 2.
