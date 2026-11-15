# Coder — Estimator rewrite part 0: quarantine + freeze goldens

**Role:** @Coder · **Run order:** **this file first** → `coder_2a_v2_rw_1_correctness.md`  
**Plan:** `agent_docs/plans/stage_2a_v2_estimator_rewrite.md` §§5, 5.1, 7.0–7.1 Phase 0, §9, §10, §13  
**Contracts:** `estimate_pipeline.md`, `project_profile.md`, `scoring.md`, `kp_document.md`, `guard.md`  
**Reviews:** `reports/code_review_002_estimator.md` (EST2 / C-001…C-005), `fix_cr002_estimator_quality.md`  
**Branch:** work only on **`refactor/estimator-rewrite`** (parent creates branch). **Do not** merge `fix/cr001-llm-api`. **Do not** develop on that CR-001 branch.

**Run Mode:** sandbox + Allowlist. No new pip deps. No live LLM in this part (fake/canned only). Deletes: `mkdir -p .trash && mv …` only. Never read `.env`. Never edit `.cursor/` (drafts under `agent_docs/drafts/` only if instructed).

**Hygiene (spell in code — do not rely on rules alone)**
- Frozen dataclasses / context objects for multi-arg boundaries; Pydantic at wire/LLM/config.
- No magic length caps / category lists / hours / rates in Python — Config SSOT / named limits.
- Russian public docstrings on new public APIs.
- Metadata-only logs (no raw TZ/answers/PD/IP).
- `src/` never imports `dev` / `tests` / `scripts` / **`legacy`**.

---

## Acceptance criteria

1. Entire **pre-rewrite** `src/estimator/` tree quarantined under `src/estimator/legacy/` (or equivalent quarantine package). Public mainline package root prepared for Simplified A (may be stubs).
2. Semantic **golden fixtures** exist for: known categories/types, **free/unmatched**, sensitive PD signals, stack expectations, risks, price/term bands, failure/decline states — under `tests/fixtures/estimator/` (and/or `data/tmp/` scratch for owner-only). No `docs/output.csv` free text.
3. Tests (may be `xfail` / documented expected-fail) that **name** C-001 (no `custom_unit` on free) and C-002 (fabricated stack) so Phase 1 closes them deliberately.
4. Config-load / privacy smoke tests sketched or extended: question_key must not bypass redaction (EST2-001 direction); PD vectors still green on answer_text path.
5. Existing offline estimator/pricing unit tests still discoverable (point at `legacy` imports if needed temporarily) OR clearly marked deferred until part 1 — document choice in progress.
6. Progress append: `READY_FOR_PART1` or `READY_FOR_TEST` only if this part alone is testable; prefer chain to part 1 before Tester.

---

## Steps

### 1. Quarantine (Q3)

- Move current implementation modules into `src/estimator/legacy/` (whole tree).
- Leave top-level `__init__.py` that either re-exports legacy temporarily **or** exposes stubs for `estimate` / `run_estimate` aliases — document which; part 2/3 replace with real facade.
- **Forbidden:** domain/application importing legacy.

### 2. Goldens

- Seed from existing `tests/fixtures/estimator/kp_samples/{a,b,c}` and synthetic free/unmatched TZ.
- Capture **expected** composition/stack/price/KP-input shape where known; mark gaps vs CR-002 as failing until part 1.

### 3. Docs touch

- One line in `manuals/architecture.md`: rewrite in progress; legacy quarantined; branch note optional.

### 4. Progress

Append to `agent_docs/progress/stage_2a_v2_estimator_rewrite.md`.

---

## Out of scope

EST2-001…005 fixes (part 1); DomainCatalog / Simplified A layout (part 2); modules/kp_slots product wiring (part 3); `mv legacy → .trash` (part 3 exit); assistant task migration (part 2/3); committing/pushing (parent).

## Verify

```bash
source scripts/dev/env.sh
scripts/dev/check.sh   # or scoped pytest if check fails only on known expected-fail — document
```
