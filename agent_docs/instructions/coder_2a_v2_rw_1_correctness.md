# Coder — Estimator rewrite part 1: EST2-001…005 correctness

**Role:** @Coder · **Run order:** after `coder_2a_v2_rw_0_freeze_goldens.md` → **this** → `coder_2a_v2_rw_2_domain_ports.md`  
**Plan:** `stage_2a_v2_estimator_rewrite.md` §4 (must-fix), §7.1 Phase 1, §9  
**Contracts:** `guard.md`, `project_profile.md`, `estimate_pipeline.md`, `scoring.md`  
**CR-002-ESTIMATOR:** C-001→EST2-002, C-002→EST2-003, C-003/C-004→EST2-004, C-005→EST2-001 + EST2-005  
**Branch:** `refactor/estimator-rewrite` only. Do **not** merge `fix/cr001-llm-api`.

**Run Mode:** sandbox. No new pip deps. Fake LLM for offline. Live only if owner asks later.

**Hygiene:** context dataclasses; limits from config once; no magic `[:200]` scatters; Russian public docs; metadata-only logs; no legacy imports into new domain.

---

## Acceptance criteria

| ID | Must prove |
|---|---|
| **EST2-001** | Clarification answers: strict request DTO; allow-list/`enum` + cap + **redact `question_key`**; safe serialization (prefer single JSON field); no raw XML-delimiter injection. Shared `tests/fixtures/pd_vectors.json`. |
| **EST2-002** | `CompositionOutcome` with explicit `needs_research`; free/unmatched without meaningful domain units → `custom_unit` + complex/review flags; **e2e free/unmatched** green (closes C-001). |
| **EST2-003** | Composer stack from validated unit/layer catalog only; **no** synthetic `unit_<key>` / unrelated rationale; load-time completeness (or explicit optional coverage). Goldens assert stack semantics (closes C-002). |
| **EST2-004** | Typed rule schemas + referential validation; policy from config evaluators; fail fast on dangling refs / unknown complexity keys / unused conflicting keys; no silent last-wins `catalog_by_key` on any retained path. |
| **EST2-005** | Strict nested Profile LLM DTO; validate policy-driving fields (gates, channels, type_tags, …) against active category/config; unknown drop counts honest. |

Also: EST-001 answer_text path remains green; no hours/₽ from LLM.

---

## Files (touch / create as needed)

| Area | Paths |
|---|---|
| Input | Adapt quarantined `input_prep` pattern into new location (or fix in place then move in part 2) — EST2-001 |
| Compose / research | Fix research stub early-return; `CompositionOutcome`; free path tests |
| Stack | New composer `stack` catalog schema (not legacy item keys); remove fabrication |
| Config | Stricter load validation; begin Config SSOT shapes if needed for EST2-004 (full DomainCatalog in part 2) |
| LLM normalize | Strict DTO + vocab validate (may live beside legacy until part 2 ports) |
| Tests | Unit/integration under `tests/unit/estimator/`, `tests/integration/` — @Coder may not write tests: leave hooks/fixtures for @Tester **or** add minimal tests if project convention allows Coder for fixtures only. **Per paths-access: @Tester owns tests.** So Coder: ensure fixtures + scratch CLI prove acceptance; Tester expands in `tester_2a_v2_rw.md`. |

Scratch: `uv run --locked python -m dev.eval estimate … --fake-llm` on free + sample TZs.

---

## Docs

- `manuals/architecture.md`: note correctness invariants EST2-001…005.
- Progress: `READY_FOR_PART2` after this part.

---

## Out of scope

Full Simplified A package tree (part 2); PromptBuilder product wiring; modules/kp_slots product (part 3); assistant task move (part 2); legacy → `.trash` (part 3).

## Verify

```bash
source scripts/dev/env.sh
scripts/dev/check.sh
# scratch free/unmatched + stack assertions as documented in progress
```
