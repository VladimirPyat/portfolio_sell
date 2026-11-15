# Tester — Estimator rewrite (S2a_v2_rw)

**Role:** @Tester · **After:** Coder parts 0→3 report `READY_FOR_TEST` on `agent_docs/progress/stage_2a_v2_estimator_rewrite.md`  
**Plan:** `agent_docs/plans/stage_2a_v2_estimator_rewrite.md` §10 exit criteria  
**Contracts:** `estimate_pipeline.md`, `project_profile.md`, `scoring.md`, `kp_document.md`, `guard.md`, `llm_layer.md`  
**CR:** `reports/code_review_002_estimator.md` EST2-001…005  
**Branch under test:** `refactor/estimator-rewrite` (do not require merge of `fix/cr001-llm-api`)

**Run Mode reminder:** default Allowlist + sandbox. For **live** LLM / kp-judge: try `full_network`, fall back to `all` per `tooling.mdc`; consider Settings → Agents → Run Mode **Auto-review** for the live batch, then switch back after `TEST_PASS`. Offline gates stay sandboxed.

**Hard rules:** Do not weaken PD / no-IP-in-log / no-raw-TZ tests. No `.env` reads. Deletes via `.trash/` only. Report in `agent_docs/reports/test_stage_2a_v2_rw.md` (or append section to existing rewrite report) — metadata only, no PD.

---

## Acceptance matrix (must pass)

| # | Check |
|---|---|
| 1 | Package Simplified A; no `src/estimator/contracts/`; no fat mainline `steps.py`; **no** `src/estimator/legacy/` after part 3 |
| 2 | EST2-001…005: question_key redaction/safe serialize; free→`custom_unit`; no fabricated stack; config fail-fast; strict profile tags/gates |
| 3 | `scripts/dev/check.sh` green |
| 4 | Goldens a/b/c + free/unmatched; EST-001 pd_vectors on answers |
| 5 | `allowed_categories`: `all` vs empty=none behavior covered |
| 6 | Modules gated (no extras on simple path); ≤1–2 catalog keys when gated; no off-catalog keys |
| 7 | `kp_inputs` present; composition root fill/render works; estimator does not import proposal fill |
| 8 | Task paths: estimate under `config/estimator/tasks/`; assistant+smoke under `config/assistant/tasks/`; `config/llm/` providers-only (no leftover estimate/assistant task YAML) |
| 9 | Public `estimate` and `run_estimate` aliases |
| 10 | Categories prefer CSV load; modality+mode on rows; separate rates.yaml |

---

## Commands

```bash
source scripts/dev/env.sh
scripts/dev/check.sh
# targeted if needed:
uv run --locked pytest tests/unit/estimator tests/unit/pricing tests/integration -q -m "not live and not live_mail"
```

Live (owner/agent with network escalation, optional):

```bash
scripts/dev/test_live.sh
# or scoped live estimate / kp-judge on samples
```

---

## Report

Write `agent_docs/reports/test_stage_2a_v2_rw.md`: commands, pass/fail vs matrix, fixture ids, run_ids for live, deviations. Append `TEST_PASS` or `TEST_FAIL` to `agent_docs/progress/stage_2a_v2_estimator_rewrite.md`.

## Out of scope

Merging branches; CR-001 llm-api merge gate; S2b widget/SSE; Phase-2 Serper research product.
