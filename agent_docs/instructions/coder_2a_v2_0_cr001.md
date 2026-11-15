# Coder instructions — Stage 2a_v2, part 0: CR-001 EST-001 (PD on clarification answers)

**Role:** @Coder (or @BugFixer) · **Run order:** **this file first** → `coder_2a_v2_1_composer.md` → `coder_2a_v2_2_kp.md` → (`coder_2a_v2_3_phase2.md`) → @Tester `tester_2a_v2.md`  
**Plan:** `agent_docs/plans/stage_2a_v2.md` §6  
**Tickets:** `agent_docs/reports/fix_cr001_estimator.md` — **EST-001 only** in this part  
**Contracts:** `estimate_pipeline.md` (clarification answers), `guard.md`  
**Rules:** `pd-boundary.mdc`, `paths-access.mdc`, `tooling.mdc`, `command-execution.mdc`, `backend-coding.mdc`

**Run Mode:** sandbox; no installs; no live LLM required.

**Hard rules**
- Close the PD hole on the **current** pipeline before composer work. Do not leave raw `answer_text` on any path that still reaches an LLM.
- Prefer existing `guard.redact_text` (or project redaction helper). Reuse `tests/fixtures/pd_vectors.json` (Tester adds tests; you may add a scratch check under `data/tmp/`).
- Never log raw TZ / answers / PD / IP. Do not weaken redaction tests.
- Do **not** implement PRICE-001 / EST-002 full catalog rewrite here (those land as equivalents in part 1 on the new units path). Optional tiny comment if legacy `(block_kind,key)` already needed for a one-line safety — not required.
- Do not edit `tests/` (Tester). Do not read `.env`.

---

## Acceptance criteria

1. Every clarification answer is PD-redacted **before** concatenation into the LLM input and before any persistence.
2. Answer count and per-answer length are validated against tracked config (add keys under `config/app.yaml` `estimate:` or `config/estimator/questions.yaml` — e.g. `max_answers`, `max_answer_chars`); oversize → explicit error / decline code, not silent truncate of PD into the prompt without redaction.
3. Delimiter / wrapper around answers cannot be confused with TZ body in a way that skips redaction (redact each answer independently, then join).
4. Scratch or existing integration path: inject a pd_vector fragment into `answer_text` → canned/fake LLM messages contain only redacted form.
5. `scripts/dev/check.sh` still green (or estimator subset + lint/typecheck if full check blocked by unrelated noise — prefer full check).
6. Progress line `READY_FOR_TEST (2a_v2 part 0 EST-001)` with file list.

Suggested commit subject (when owner asks to commit): `fix(estimator): redact clarification answers before LLM`

---

## Implementation notes

- Primary site: `src/estimator/pipeline.py` (today appends raw `answer_text` after redacting only `tz_text`).
- Factor a small helper e.g. `prepare_estimate_input(tz, answers, caps) -> redacted_blob` used by pipeline (and later Phase 2 / CLI `--answers`).
- Keep assistant / other packages untouched.

## Docs

- One sentence in `manuals/architecture.md` estimator section: clarification answers are server-redacted like TZ (D / pd-boundary).
- No configuration_guide wall of text — document new cap keys if added.

## Out of scope

PRICE-001, EST-002, EST-003, composer, KP render, judge.
