# Fix tickets CR-002 — estimator quality / architecture rewrite

Source: `agent_docs/reports/code_review_002.md`  
Owner: @Planner → @Coder (rewrite) · Review-ID: **CR-002** · Verdict: PASS_WITH_WARNINGS  
Module scope: `src/estimator/` (and only the estimator-facing edges of `src/pricing/` / `src/proposal/` if the rewrite moves KP assembly)  
Commit policy: **rewrite-oriented** — prefer one (or few) coherent commits that replace the module shape, not drive-by patches inside `steps.py`.

## Intent

Record **code-hygiene / architecture debt** that makes a **full estimator rewrite** preferable to incremental refactor. Reuse, do not rewrite from scratch:

- Prompts: `src/llm/prompts/estimate_*` (and related task YAML under `config/llm/`)
- Tracked policy: `config/estimator/*`, `config/pricing/*` (units, rates, catalog as long as legacy scoring remains)
- Contracts: `agent_docs/contracts/estimate_pipeline.md` (+ related profile/scoring contracts)

Do **not** invent new product behavior in these tickets. Fold open CR-001 estimator CRITICAL work (PRICE-001, EST-002) into the same rewrite plan rather than patching legacy twice.

## Findings mapped (this module)

| CR-002 | Theme |
|---|---|
| I-001 | God-module `steps.py` (LLM + parse + coerce + orchestration) |
| I-002 | Magic numbers / duplicated truncate / votes≠loop |
| I-003 | Fat if-chains; dual policy (YAML composer vs Python legacy normalize) |
| I-004 | Large arg lists vs context objects |
| I-005 | Missing Russian public docstrings |
| I-006 | Dual composer+legacy pipeline + KP mixed in |
| I-007 | Incomplete dropped accounting / opaque errors |
| I-008 | Residual hardcoding (pairs with CR-001 C-003) |
| N-009…N-012 | Order stability, shared JSON helper, type ignores, package API |

## Tickets

### Rewrite epics

**EST-Q-001 — Split estimator into layered packages (rewrite skeleton)**

- Scope: replace the current flat `src/estimator/*.py` god-files with a clear layout, e.g.:
  - `context` / deps dataclasses
  - `llm_steps` (thin): prompt vars + call only
  - `normalize` / `facts`: coerce ProfileFacts from LLM DTO using schema+vocab config
  - `rules`: pure profile derivation (policy objects)
  - `compose`: unit plan (keep today’s composer semantics)
  - `pipeline`: orchestration only (composer mainline)
- Acceptance criteria:
  - No single module mixes OpenAI/LLM client I/O, JSON repair, fact coerce, and business derivation.
  - Public entrypoint remains `estimate(...)` + `EstimatorDeps` (or documented successor).
  - Prompts stay under `src/llm/prompts/estimate_*`; vocabs/types/policy stay in `config/estimator/`.
  - Offline estimator/composer tests updated to new imports; `scripts/dev/check.sh` green for touched scope.
- Dependencies: none (start here).
- Suggested commit subject: `refactor(estimator): split steps into layered rewrite skeleton`

**EST-Q-002 — Policy objects and config-owned limits (no magic in code)**

- Scope: evidence/purpose max lengths, confidence enums, vote iteration count, channel/integration caps, code-added keys, GPU/latency/PD fallbacks that still live in Python.
- Acceptance criteria:
  - Limits come from schema Field constraints and/or validated YAML (extend `normalize_policy.yaml` / profile config as needed).
  - One coerce helper truncates/validates; no scattered `[:200]` / `isinstance` copies.
  - `votes=N` runs exactly N profile calls when N>1 (or votes>1 is rejected/documented).
  - Legacy `normalize_items.py` preference tables are either deleted with legacy path or moved to config — not left as a second SSOT.
  - Satisfies spirit of CR-001 EST-002 inside the rewrite.
- Dependencies: EST-Q-001.
- Suggested commit subject: `refactor(estimator): move limits and normalize policy out of code`

**EST-Q-003 — Composer-only orchestration; quarantine or remove legacy**

- Scope: `pipeline.py` dual path; ThreadPool items; `catalog_by_key` legacy scoring; KP fill location.
- Acceptance criteria:
  - Default path is composer-only per `estimate_pipeline.md`.
  - Legacy blocks/items either removed or isolated under an explicit eval-only adapter with lossless `(block_kind, key)` identity (PRICE-001).
  - KP fill/render is not a broad `except Exception` buried in estimator orchestration — typed failure + metadata-only log.
  - Parallel collection (if any remains) is index-stable (N-009 / EST-003).
- Dependencies: EST-Q-001; PRICE-001 if legacy retained.
- Suggested commit subject: `refactor(estimator): composer-only pipeline; quarantine legacy`

**EST-Q-004 — Context objects + Russian public API docs**

- Scope: replace long kwargs lists; document public surfaces.
- Acceptance criteria:
  - Step/rule/score boundaries take small frozen dataclasses (request/context), not 6–8 loose parameters.
  - Every public class/function in the new package has a concise **Russian** docstring (role, in/out, errors).
  - Package `__all__` matches the supported API; no odd re-exports.
- Dependencies: EST-Q-001 (can land with it or immediately after).
- Suggested commit subject: `docs(estimator): context objects and Russian public docstrings`

**EST-Q-005 — Coerce/meta honesty and error taxonomy at estimator boundary**

- Scope: `dropped_values` completeness; repair/validation vs provider failures; majority merge clarity.
- Acceptance criteria:
  - Every coerce path contributes to dropped counts (no `_fact(...)[0]` discards).
  - Schema/repair failure is distinguishable from transport/`LlmUnavailable` in logs and `EstimateResult` flags/error codes (align with LLM-layer CR-001 work when available).
  - Majority-vote behavior is tested or removed if unused in prod config.
- Dependencies: EST-Q-001; coordinate with `fix_cr001_llm.md` if sharing structured-call helper (N-010).
- Suggested commit subject: `fix(estimator): honest coerce metrics and step error codes`

### Process (optional, no `.cursor/` edit by agents)

**PROC-Q-001 — Ensure backend-coding rule is attached for estimator work**

- Scope: agent instructions / Planner coder briefs only (propose rule-glob changes under `agent_docs/drafts/cursor_rules/` if desired).
- Acceptance criteria: rewrite instructions explicitly require `backend-coding.mdc` constraints (no magic numbers, Russian docstrings, layering).
- Dependencies: none.
- Note: `backend-coding.mdc` is `alwaysApply: false` — attachment risk recorded in CR-002.

## Implementation order

1. EST-Q-001 (skeleton / layer split)
2. EST-Q-004 (contexts + Russian docs — early so the new API is documented)
3. EST-Q-002 (policy/config; absorbs EST-002)
4. EST-Q-003 (composer-only; absorbs PRICE-001 / EST-003 as needed)
5. EST-Q-005 (metrics/errors)
6. PROC-Q-001 when writing Planner instructions for the rewrite stage

## Out of scope

- Piecemeal “clean up `normalize_profile_facts` in place” without layer split
- Rewriting prompts or dumping YAML into Python
- LLM port split internals (`fix_cr001_llm.md`) except optional shared JSON helper
- API/SSE / landing changes
- Reading `.env` or weakening PD tests

## Constraints

- Never log raw ТЗ / answers / PD / IP / secrets.
- Do not weaken redaction or no-PD-in-log tests.
- Prefer `mv` to `.trash/` over deleting legacy modules until eval confirms composer coverage.
- Run `scripts/dev/check.sh` (or estimator unit + integration) before handoff.
- Agents never edit `.cursor/`; drafts only under `agent_docs/drafts/cursor_rules/`.
