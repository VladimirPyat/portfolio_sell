# Tester instructions — Stage 2a (estimator core + eval)

**Role:** @Tester · **Run order:** after `coder_2a_2_core.md` (`READY_FOR_TEST (part 2)`) for §1–§2; after the owner froze labels (`review-import` done) for §3
**Plan:** `agent_docs/plans/stage_2a.md` (§7 exit criteria, §8 eval procedure)
**Contracts:** `project_profile.md`, `scoring.md`, `estimate_pipeline.md`, `llm_layer.md`, `guard.md`
**Rules:** `pd-boundary.mdc`, `paths-access.mdc` (`tests/` is yours), `tooling.mdc`, `command-execution.mdc`

**Run Mode:** offline tests in the sandbox. Live smoke + eval runs need the provider key and network → `required_permissions: ["all"]` (S1 experience), batched: `scripts/dev/test_live.sh` and `scripts/estimator/live_batch.sh eval-run`. No containers / browsers → no Auto-review switch needed.

**Hard rules**
- Fixtures are **synthetic** ТЗ written by you (themes may follow `/work/ai_price_count/_data/input_tz`, RO), never rows of `docs/output.csv`.
- `agent_docs/reports/test_stage_2a.md` (tracked) carries aggregates and `sample_id`s only — no titles, urls, descriptions, evidence quotes, fl.ru ids.
- Do not weaken checks to go green; contract mismatch → bug report (`agent_docs/reports/bug_stage_2a_*.md`).

---

## 1. Offline tests (mocked LLM) — `tests/unit/estimator/`, `tests/unit/pricing/`, `tests/unit/analogs/`, `tests/integration/`

Fixtures: `tests/fixtures/estimator/` — synthetic ТЗ texts + canned LLM JSON per step, at least:

| # | Case | Expect |
|---|---|---|
| F1 | sentiment / spam binary classification, small volume | `classify_binary`, classic NLP + LLM «либо / либо», `cloud`, no GPU |
| F2 | «нужен RAG» over 5 small files | `retrieval_size = tiny`, in-prompt option, client-tech verdict `alternative`, no Qdrant |
| F3 | clinic appointment bot | `pd_level = sensitive` (healthcare), `pd_measures` added, deployment on-prem / ru per rules |
| F4 | employee identification by face | biometrics → `sensitive`, `accuracy_tier = critical`, `quality` items, manual biometrics flag |
| F5 | call analytics for a chain of car services | `load_level ≥ medium`, on-prem option offered |
| F6 | realtime voice bot, trivial logic | realtime add only on voice / STT / TTS items; logic k = 1.0 |
| F7 | multi-agent (3) + Telegram + amoCRM, accuracy high | reproduces worked example A |
| F8 | plain website without AI | `decline / not_ai`, no price |
| F9 | «разработка строго на C++» | `decline / stack_not_supported`; F9b: «интеграция с нашей системой на Java по API» stays in scope |
| F10 | rich UI words without signals | `rich_web_app` downgraded to `simple_web` + flag |

Test areas:
1. Config: valid load; each cross-reference error and bad value → `AppConfigError` naming file + key; `estimate` section validation.
2. Profile rules: every derivation and threshold (100 / 10 000), defaults, GPU never for `tiny`, gate paths, assumptions list.
3. LLM step validation: unknown values / kinds / keys / reasons dropped and counted; extra fields with hours / ₽ rejected or ignored (never reach scoring); one repair then `provider_unavailable`; `votes = 3` majority.
4. Pricing: every formula shape; adds scope + cap; overheads; timeline excludes pre-contract and fixes; rounding; min price; ranges → bands; worked examples A (≈ 144 h / 216 000 ₽ / 7 wk) and B (≈ 119 h / 179 000 ₽ / 6 wk); determinism (same input twice → equal output).
5. Sensitivity: threshold, sort, cap, linked item swap (`corpus_size`), volume ranges, `defer_in_kp` → `open_questions`.
6. Stack rules: first match, any-of conditions, ≤ 2 options, fallback entry exists for every catalog item (iterate the real config).
7. Analogs: lookup ranking / fallback / confidence; index loader rejects rows with text fields; missing index → `confidence = low`.
8. Pipeline integration: F1–F10 end-to-end with canned LLM; parallel step 4 (fake with delays); one block failure fails the estimate; logs captured → no ТЗ text, no evidence, no PD vector strings (`tests/fixtures/pd_vectors.json` in a ТЗ → redacted before the fake LLM sees it).
9. CLI `estimate` with a fake factory: exit codes, JSON shape.
10. No disclosure: no `title` / `description` / `url` keys in index rows or `EstimateResult`; no embedding / search calls (spy on the client).

Gate: `scripts/dev/check.sh` exit 0.

## 2. Live smoke — `tests/live/test_estimate_smoke.py` (`@pytest.mark.live`)

One synthetic ТЗ (F7-like) through `estimate()` with the real provider: status `estimated`, blocks non-empty, price > 0, weeks ≥ 1, every item key in the catalog, meta has three task models. Run `scripts/dev/test_live.sh` with `required_permissions: ["all"]`; record which permission worked.

## 3. Eval run (after owner froze labels)

1. `scripts/estimator/live_batch.sh eval-run` (`all`) → `report.md` / `report.json` under `data/eval/results/estimator/<run_id>/`.
2. Check exit criteria §7 of the plan: PD recall ≈ 100 %, zero rich-UI / GPU false positives, accuracy per key field, stability (identical derived profile ≥ 90 %, hours max / min ≤ 1.25), band share (price ≥ 60 %, days ≥ 50 % — informational until owner calibration).
3. Write `agent_docs/reports/test_stage_2a.md`: offline results, live smoke, eval aggregates (copy numbers, not text), list of `sample_id`s failing PD recall / false positives / stability, per-category band table, observations for calibration (which families look inflated / deflated). Verdict `TEST_PASS` / `TEST_FAIL` for criteria 1–6, 8–9; criterion 7 = report for the owner's calibration decision.
4. `manuals/manual_testing.md` § S2a: owner HITL — run CLI `estimate` on 2–3 own ТЗ, read the eval report, decide calibration.
5. Append to `agent_docs/progress/stage_2a.md` (`TEST_PASS` / `TEST_FAIL` + report path).
