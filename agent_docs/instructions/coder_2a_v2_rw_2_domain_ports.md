# Coder — Estimator rewrite part 2: Simplified A + DomainCatalog + PromptBuilder + Config SSOT

**Role:** @Coder · **Run order:** after part 1 → **this** → `coder_2a_v2_rw_3_prompts_legacy.md`  
**Plan:** `stage_2a_v2_estimator_rewrite.md` §§5–8, §9 locks 1/7/8/9/10  
**Contracts:** `estimate_pipeline.md`, `project_profile.md`, `scoring.md`, `llm_layer.md`, `assistant.md` (task path notes)  
**Branch:** `refactor/estimator-rewrite`. Do **not** merge `fix/cr001-llm-api`.

**Run Mode:** sandbox. No new pip deps. Prefer Auto-review only if live LLM needed (not required here).

**Hygiene (per module — mandatory)**
- `domain/`: pure policy; frozen models; **no** llm/proposal/loaders/legacy imports.
- `application/`: service + ports + policies + PromptBuilder; few-arg contexts.
- `adapters/`: I/O only; thin.
- Public Russian docstrings; no magic catalogs in code.

---

## Acceptance criteria

1. Package layout matches **Simplified A** (§5): `domain/`, `application/`, `adapters/`; optional thin `schemas.py`; **no** `src/estimator/contracts/`.
2. Public API: **`estimate`** and **`run_estimate`** aliases both work.
3. **`DomainCatalog`** loaded from Config SSOT:
   - **categories** prefer **`config/estimator/categories.csv`** (YAML allowed); each row: key, description, `is_rejected`, **`modality`**, **`mode`**, copy keys, refs — **no** `type_matrix.yaml`.
   - **components** CSV or YAML; `allowed_categories`: sentinel **`all`** = every category; **empty/omitted = none**.
   - **units** + separate **`config/pricing/rates.yaml`**.
   - tags/stack/risks/normalize/questions/derived as plan §8; nested stay YAML.
   - Flat CSV|YAML → same typed models; one format per file; fail-fast referential checks (EST2-004).
4. **`PromptBuilder`**: skeleton `.md` + DomainCatalog closed lists only — no hardcoded enum lists in prompts or builder.
5. Task bindings:
   - All `estimate_*` (profile, modules stubs OK until part 3, kp_slots stubs OK until part 3, **kp_judge**, **prelabel**) under **`config/estimator/tasks/`**.
   - `assistant_classify`, `assistant_answer`, **`smoke_*`** under **`config/assistant/tasks/`**.
   - **`config/llm/`** = `providers.yaml` (+ optional shared defaults) **only**.
6. Ports: ProfileClassifier, Pricer, AnalogProvider — pricing/analogs schemas stay in those packages; estimator adapters only.
7. Composer mainline callable via new service; legacy readable as examples only (no domain import).
8. Manuals tree + configuration guide updated; `manuals/architecture.md` «Структура проекта» includes `config/assistant/`, `config/estimator/tasks/`.
9. `scripts/dev/check.sh` green for touched scope.

---

## New / approved folders (create + track)

| Path | Purpose | Git |
|---|---|---|
| `config/estimator/tasks/` | Estimate scenario LLM bindings | tracked |
| `config/assistant/` | Assistant config root | tracked |
| `config/assistant/tasks/` | Assistant + smoke bindings | tracked |
| `src/estimator/domain|application|adapters/` | Simplified A | tracked |

Already listed in `agent_docs/drafts/cursor_rules/rules/paths-access.mdc` Project folders — human merges to `.cursor/`.

---

## Files to create / migrate (indicative)

| Create / move | Notes |
|---|---|
| `src/estimator/domain/models.py` (+ profile, composition, stack, risks, catalog, normalize, errors) | Merge enums+dataclasses |
| `src/estimator/application/{service,ports,policies,prompt_builder,kp_inputs}.py` | kp_inputs may stub until part 3 |
| `src/estimator/adapters/{llm_profile,input_prep,analogs,pricing,config_loader}.py` | No proposal fill adapter (Q5) |
| `config/estimator/categories.csv` | Seed from types/classification drafts — **do not parse .md at runtime** |
| `config/estimator/components.csv` or `.yaml` | allowed_categories rules |
| `config/estimator/stack.yaml` | unit/component keyed — replace draft legacy stack_catalog for composer |
| Move `config/llm/estimate_*.yaml` → `config/estimator/tasks/` | Wire factory lookup |
| Move `config/llm/assistant_*.yaml`, `smoke_*.yaml` → `config/assistant/tasks/` | Update llm client task resolution |
| Keep `config/llm/providers.yaml` | Infra only |

Update `dev.eval` / assistant loaders to new task paths.

---

## Docs

- `manuals/architecture.md`, `configuration_guide.md`, `quickstart.md`
- Sync `contracts/llm_layer.md` task path table to new locations (changelog line)
- Progress: `READY_FOR_PART3`

---

## Out of scope

Full modules/kp_slots LLM product behavior (part 3); `mv legacy → .trash` (part 3); S2b API; Phase-2 Serper research.

## Verify

```bash
source scripts/dev/env.sh
scripts/dev/lint.sh
scripts/dev/typecheck.sh
scripts/dev/check.sh
```
