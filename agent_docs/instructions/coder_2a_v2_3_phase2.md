# Coder instructions — Stage 2a_v2, part 3: Phase 2 clarifications + research agent

**Role:** @Coder · **Run order:** only after Phase 1 **TEST_PASS** (or owner explicit skip) → **this file** → Tester re-run sections in `tester_2a_v2.md` § Phase 2  
**Plan:** `agent_docs/plans/stage_2a_v2.md` §5 Phase 2, §9 criteria 8–9  
**Contracts:** `estimate_pipeline.md`, `project_profile.md`, `scoring.md`, `llm_layer.md`, `guard.md`  
**Rules:** `pd-boundary.mdc` (D-010 search), `llm-wrapper-design.mdc`, `paths-access.mdc` (`data/estimator/rule_drafts/` ignored), `tooling.mdc`

**Run Mode:** sandbox for unit logic; live research smoke needs network → Tester/owner with `required_permissions: ["all"]` (or `full_network` first). No new pip deps.

**Hard rules**
- Every clarification answer → same EST-001 redaction helper before LLM / re-compose.
- Research search query = **abstract domain** only — never client TZ, names, phones, URLs with PD, or raw evidence quotes.
- Cap search calls per estimate (D-010) via config.
- Rule drafts: no free-text client TZ; store structured draft + sources metadata under `data/estimator/rule_drafts/` (gitignore); never log secrets.
- Do not break Phase 1 default path (feature flags / `clarification_policy`).

---

## Acceptance criteria

1. `ask_now` (CLI simulation OK): up to 5–6 arch-priority questions; apply answers → full re-run from classify; leftovers → `open_questions` / KP arch_questions.
2. Answer caps + redaction covered; pd_vectors in answers never reach LLM raw.
3. Research agent: when composer finds no similar rule — call search adapter (Serper / provider-native already in stack) with abstract query → draft `{type, units[], stack_options, risks, sources, coefficient_note}` → persist draft file → estimate uses draft with +30 % on introduced unit hours + `rule_draft` + `complex_conditions`.
4. If research returns nothing usable → existing `custom_unit` path.
5. Offline tests with fakes (no network): stub search returns fixtures; pipeline flags correct.
6. Manuals + progress `READY_FOR_TEST (2a_v2 Phase 2)`.

---

## Implementation sketch

| Piece | Notes |
|---|---|
| `src/estimator/clarify.py` | select questions, merge answers into next input (redacted) |
| `src/estimator/research.py` | search → draft → disk; injectable search port |
| `config/llm/estimate_research.yaml` + prompt | structured draft only |
| `config/app.yaml` / estimator | `research.enabled`, `search_max_calls`, `rule_drafts_dir` |
| `.gitignore` | `data/estimator/rule_drafts/` |
| CLI | `--answers`, optional `--research` |

API/SSE widget loop stays S2b — CLI proves the loop.

## Docs

architecture + configuration_guide: research flag, draft folder, search cap; disclosure unchanged (no overclaim).

## Out of scope

T-1 references; HTML KP; changing PD retention; installing new packages.
