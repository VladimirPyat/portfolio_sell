# Tester instructions — Stage 2a_v2 (composer + KpDocument + KP judge)

**Role:** @Tester · **Run order:** after Coder `READY_FOR_TEST (2a_v2 Phase 1)` for §1–§4; after Phase 2 coder for §5  
**Plan:** `agent_docs/plans/stage_2a_v2.md` §8–§9  
**Contracts:** `estimate_pipeline.md`, `project_profile.md`, `scoring.md`, `kp_document.md`, `guard.md`  
**CR tickets:** `reports/fix_cr001_estimator.md` EST-001 (mandatory); PRICE-001/EST-002 spirit on **new** units/policy  
**Rules:** `pd-boundary.mdc`, `paths-access.mdc` (`tests/` yours), `tooling.mdc`, `command-execution.mdc`

**Run Mode:** offline in sandbox. Live estimate smoke + KP judge live → `required_permissions: ["all"]` (try `full_network` first for judge-only if documented). No containers/browsers → no Auto-review switch required for Phase 1. Phase 2 research live may need Auto-review if many network calls — optional note to owner.

**Hard rules**
- Fixtures: synthetic + `kp_samples` TZs; **never** paste `docs/output.csv` free text into prompts/fixtures committed to git.
- Reports: `agent_docs/reports/test_stage_2a_v2.md` — aggregates, fixture ids, scores; no PD, no evidence dumps with phones.
- Do not weaken PD/redaction/uniqueness tests to go green.
- Judge must not receive internal hours tables / analog rows — assert judge prompt/payload builders exclude them.

---

## 1. Offline — EST-001 + composer + KP (mocked LLM)

Locations: `tests/unit/estimator/`, `tests/unit/pricing/`, `tests/unit/proposal/`, `tests/integration/`, fixtures under `tests/fixtures/estimator/` (+ `kp_samples/`, `pd_vectors.json`).

### 1.1 EST-001 (CRITICAL)
- Answers containing strings from `pd_vectors.json` are redacted before fake LLM sees messages.
- Over-long / too many answers → validated error (no raw leak).
- Logs capture → no raw answer / vector plaintext.

### 1.2 Config / PRICE-001 / EST-002 spirit
- Duplicate unit keys in a temp YAML → `AppConfigError`.
- Policy-driven code-added units: changing YAML changes compose output without code edit (at least one assertion).
- Legacy catalog path (if still present): either disabled by default or resolves without key shadowing.

### 1.3 Composer + scoring
- Gate fixtures: no_ai, stack_not_supported, unclear/scam as configured.
- Type templates produce expected skeleton unit keys for at least `chat_bot`, `documents_pipeline`, `image_analysis`.
- √/anchor volume monotonicity; R-class amounts; risk reserve cap; determinism.
- Client formatters: `term_ru` / `price_ru` present; rendered KP has **no** per-unit hour table.

### 1.4 KpDocument + render
- Golden: load draft or fixture `kp.json` for a/b/c → `render_kp_text` equals golden text (whitespace-normalized).
- Pipeline mocked end-to-end on a/b/c `tz.md`: status estimated or complex as appropriate; risks omit when no signal; faces → complex_conditions when rules say so.
- Validator rejects over-long risk prose / too many arch_questions.

### 1.5 Judge offline
- `--fake-llm` kp-judge on 3 samples writes result dir under `data/eval/results/kp_judge/` (or tmp) with structured scores; payload inspection: only TZ+KP text fields.

Gate: `scripts/dev/check.sh` exit 0.

---

## 2. Live smoke — estimate (`@pytest.mark.live`)

One synthetic TZ through composer path: `estimated`, non-empty units, price > 0, KpDocument validates, rendered text non-empty, meta lists models. Prefer `scripts/dev/test_live.sh` with filter if available; else targeted pytest. Record permission that worked.

---

## 3. KP judge eval (live) — runbook

1. Ensure provider key present (owner env; do not print).
2. Run Coder’s CLI, e.g.:
   ```bash
   source scripts/dev/env.sh
   uv run --locked python -m dev.eval kp-judge \
     --tz-dir tests/fixtures/estimator/kp_samples \
     --out data/eval/results/kp_judge/<run_id>
   ```
   (Exact flags = Coder’s; adjust in report if renamed.)
3. Inputs must include at least a/b/c TZs; optional +2 synthetic.
4. Verify each result: scores present; comments short; no hour tables in judge input artifact; no PD vectors unredacted.
5. Summarize medians / fails in `agent_docs/reports/test_stage_2a_v2.md`.

Pass bar (Phase 1): judge **runnable** and produces schema-valid scores for all 3 samples; owner judges quality thresholds later (no hard numeric cutoff unless owner sets one mid-stage).

---

## 4. Report + HITL

1. Write `agent_docs/reports/test_stage_2a_v2.md`: offline, live smoke, judge aggregates, EST-001 status, deviations.
2. Fill `manuals/manual_testing.md` § S2a_v2: owner runs CLI on own TZ; opens rendered KP; optional judge.
3. Append `agent_docs/progress/stage_2a.md` (or `stage_2a_v2` if created): `TEST_PASS` / `TEST_FAIL` + report path.

Verdict **TEST_PASS (Phase 1)** when plan §9 criteria 1–7 hold.

---

## 5. Phase 2 (after `coder_2a_v2_3_phase2.md`)

Offline: clarification re-run with redacted answers; research with fake search → rule_draft +30 % / complex; no client text in search query (assert).  
Live (optional): one research path with network — metadata only in logs.  
Append Phase 2 section to the same test report; progress `TEST_PASS (Phase 2)` / fail.

---

## Out of scope

HTML Jinja KP; API/SSE; freelance band recalibration (legacy eval may stay informational); T-1.
