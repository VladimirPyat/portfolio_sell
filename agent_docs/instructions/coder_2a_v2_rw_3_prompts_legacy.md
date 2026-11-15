# Coder — Estimator rewrite part 3: modules + kp_slots + drop legacy

**Role:** @Coder · **Run order:** after part 2 → **this** → hand off `@Tester` / `tester_2a_v2_rw.md`  
**Plan:** `stage_2a_v2_estimator_rewrite.md` §§4–7 Phase 4–5, §9 locks 5/6/3, §10 exit  
**Contracts:** `estimate_pipeline.md`, `kp_document.md`, `scoring.md`, `project_profile.md`  
**Branch:** `refactor/estimator-rewrite`. Do **not** merge `fix/cr001-llm-api`.

**Run Mode:** sandbox for offline; live LLM / Serper only if owner asks (not default). Recommend Auto-review only for live steps.

**Hygiene:** PromptBuilder injects catalog lists only; no hours from LLM; no off-catalog unit keys without research/`custom_unit` path; Russian docs on new public surfaces.

---

## Acceptance criteria

1. **`estimate_modules`** (task under `config/estimator/tasks/`): separate LLM call(s), **only** when complexity/unmatched policy allows; after catalog compose, add **≤1–2 catalog** unit keys if gaps — never hours; never invent off-catalog keys (true unknowns → research stub / `custom_unit`).
2. **`estimate_kp_slots`**: mandatory short texts — inputs, outputs, TZ-deviations, risk wording hooks — via PromptBuilder + DomainCatalog; produce typed **`kp_inputs`** / slot payload on EstimateResult (or sibling field).
3. **Q5:** estimator **does not** call proposal fill/render; composition root (`dev.eval` / later api) calls `proposal` using `kp_inputs`.
4. CLI / eval path: TZ → estimate (+ kp_inputs) → fill/render **outside** estimator package; samples a/b/c produce usable KP text with real slot content (not empty placeholders).
5. Profile prompt adapted to strict DTO + vocab from catalog; version bump.
6. **Legacy exit:** `mkdir -p .trash && mv src/estimator/legacy .trash/` (or equivalent). No permanent `legacy/`. Blocks/items YAML/prompts discarded / not on mainline.
7. No fabricated stack; free/unmatched still get `custom_unit` (regress EST2-002/003).
8. Manuals + contracts reflect **implemented** capabilities only (no overclaim).
9. `scripts/dev/check.sh` green; progress `READY_FOR_TEST` for rewrite.

---

## Files

| Area | Work |
|---|---|
| `application/kp_inputs.py` | `build_kp_inputs` from profile + risks + slot LLM outs |
| `adapters/llm_profile.py` (+ modules/slots clients) | Task bindings; PromptBuilder vars |
| `config/estimator/tasks/estimate_modules.yaml` | Wire + gated policy flag from DomainCatalog |
| `config/estimator/tasks/estimate_kp_slots.yaml` | Wire |
| `src/llm/prompts/estimate_modules_*`, `estimate_kp_slots_*` | Skeletons only — closed lists injected |
| `dev/eval` estimate / estimate-kp | Composition root: estimate then proposal.fill/render |
| Remove / trash | `legacy/`; deprecate blocks/items tasks and catalogs |

---

## Docs

- `manuals/architecture.md`: final pipeline (modules gate, kp_inputs, KP outside).
- `manuals/configuration_guide.md`: tasks dirs, categories.csv, allowed_categories, rates.yaml.
- `manuals/quickstart.md`: rewrite CLI examples.
- `manuals/manual_testing.md`: HITL estimate + KP for a/b/c if missing steps.
- Sync `estimate_pipeline.md` / `llm_layer.md` changelog if paths/behavior finalized.

---

## Out of scope

S2b SSE/widget; Phase-2 live research+search (stub `needs_research` only); merging to master; CR-001 llm-api merge.

## Verify

```bash
source scripts/dev/env.sh
scripts/dev/check.sh
uv run --locked python -m dev.eval estimate --tz tests/fixtures/estimator/kp_samples/a_cosmetics_consultant/tz.md --fake-llm
# + KP fill at composition root; free/unmatched case
```
