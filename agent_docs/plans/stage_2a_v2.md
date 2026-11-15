# Stage 2a_v2 — composer + units + KpDocument text + KP judge (toward S2b)

Status: **INSTRUCTIONS_READY** · Updated: 2026-11-15  
Owner go-ahead: «давай попробуем» (plan + Phase B instructions in one pass).  
Prior stage: `plans/stage_2a.md` (blocks/items catalog path shipped; calibration + KP samples).  
Rules SSOT: `drafts/stage_2a_estimation_rules.md` (**APPROVED**).  
CR fold-in: `reports/fix_cr001_estimator.md`.  
Instructions (run order): `coder_2a_v2_0_cr001.md` → `coder_2a_v2_1_composer.md` → `coder_2a_v2_2_kp.md` → (`coder_2a_v2_3_phase2.md` after Phase 1 exit) → `tester_2a_v2.md`.  
Contracts: `estimate_pipeline.md`, `project_profile.md`, `scoring.md`, `kp_document.md` (new) — REFINED in stage 2a_v2.  
Masterplan deltas → §10 (Architect / owner).

## 1. Goal

Replace the unstable LLM blocks/items catalog decomposition with a **code composer** (type template + tag rules → units) whose hours/rates are deterministic (R1–R4), then fill a fixed **KpDocument** JSON and render **plain-text КП** with no LLM on assembly. Add a **separate KP judge** eval (TZ + rendered KP → structured scores). Ship Phase 1 (basic path + research stub) first; Phase 2 (clarifications loop + research+search) stays in the same plan as a later coder part.

## 2. Baseline (after S2a)

| Area | State |
|---|---|
| `estimator` / `pricing` | Profile → blocks → items → normalize → stack → score; CR-001 open (EST-001 CRITICAL PD on answers; PRICE-001 catalog identity; EST-002 hard-coded policy) |
| `proposal` | Draft Jinja blank + `kp_plain.txt` exist; **jinja2 not installed**; no KpDocument pipeline |
| KP samples | `drafts/kp_samples/{a,b,c}/` — `tz.md`, `kp.json`, `render_kp_text.py` |
| `dev/eval` | estimate CLI, sample/prelabel/run/report on freelance band |
| Out of this stage | T-1 reference projects; HTML КП (S2b); API/SSE/widget estimate; Pydantic AI / LangGraph; LLM client cleanup CR (parallel, additive only here) |

## 3. Scope

### In (product — full; code — phased)

| Area | Deliverable |
|---|---|
| CR-001 slice 0 | **EST-001** on the **current** answer path before / as gate to new work |
| Classification | Gate + modality×mode types + tags per rules / `classification_v5` — LLM facts, code gate & derived |
| Composer | `types.yaml` + `units.yaml` + tag rules → unit list; ≤2 `llm_extra`; no hours from LLM |
| Scoring | Unit hours (√ scale) × R1–R4 / org rates; stages; risk reserve; calendar; min price; **no hour table in client KP** |
| Stack | Per unit / layer from catalog after modifiers (reuse / extend `stack_catalog`) |
| Risks | Closed catalog; emit only if probable; ≤2–3 sentences; empty → omit §4 |
| KpDocument + render | Schema + validator + fill from estimate; plain-text template (stdlib; port of `render_kp_text.py`) in `src/proposal/` |
| Research | **Phase 1 stub** → `custom_unit` + `complex_conditions` / `rule_draft` flag; **Phase 2** Serper abstract query → draft rule queue |
| Clarifications | **Phase 1** defaults + `open_questions` / `arch_questions`; **Phase 2** ≤5–6 arch questions, re-run after answers (all answers redacted) |
| Judge eval | Offline fixtures + live judge task; report under `data/eval/results/kp_judge/` + summary in `agent_docs/reports/` |
| Docs | architecture / configuration / quickstart + manual_testing HITL for CLI + judge |

### Out
- T-1 reference store / lookup  
- jinja2 HTML КП (S2b; keep existing blank files untouched except if Coder must not break imports)  
- `POST /estimate` / SSE / widget wiring (S2b)  
- Extending old `catalog.yaml` blocks/items as the **mainline** (legacy path may remain temporarily but CLI default = composer)  
- New pip deps (none); Serper already in stack for Phase 2 wiring  

## 4. Pipeline (target)

```text
guard redact ТЗ (+ redact every clarification answer — EST-001)
 1  classify / facts (LLM)     → type, tags, IO signals, risk signals, ambiguities
 2  profile rules + gate (code) → decline | continue; hard nodes; tier; defaults
 3  modules / tags polish (LLM, capped) → scale params / extras keys only (optional merge with step 1)
 4  composer (code)            → units from type template + tag rules (+ ≤2 llm_extra)
 4r research                   → Phase1 stub | Phase2 search→rule_draft (+30% on introduced units)
 5  stack by units (code)
 6  score (code)               → internal hours / R-class / stages / term+price strings
 7  risk gate (code ± LLM score on catalog keys) → risks[] only if probable
 7a questions (code)           → arch_questions / materials; Phase1 open defaults
 8  fill KpDocument (code + short LLM slot texts for IO/proposals only)
 9  render plain text (code)   → no LLM
---
eval: judge (LLM) on redacted TZ + rendered KP only → scores + comments
```

Hours, rates, stage totals, stack choice, KP mode, risk **selection**: **code only**.

## 5. Phase split

### Phase 1 — basic (exit this stage’s first TEST gate)

- EST-001 closed on any live answer path.  
- Composer + units + R1–R4 scoring + stack + KpDocument fill + plain-text render.  
- Unanswered questions → type/tag **defaults**; listed in KP as proposals / arch_questions.  
- Research = stub (`custom_unit` S/M/L or complex mode + consult phrase).  
- CLI: TZ file → `EstimateResult` + `KpDocument` JSON + rendered text for samples a/b/c.  
- KP judge runnable offline (canned) + live on ≥3 sample TZs.  
- Offline `scripts/dev/check.sh` green.

### Phase 2 — same plan, later coder part (`coder_2a_v2_3_phase2.md`)

- Clarification loop (widget-shaped): ≤5–6 architecture-first questions; answers redacted; re-compose.  
- Research agent + search (D-010 cap); abstract domain query only (no client/PD text); rule draft → ignored review folder; unfamiliar-domain +30%; KP `complex_conditions`.  
- Optional richer slot polish only if template gaps remain (still no LLM on final assembly).

## 6. CR-001 fold-in order (locked)

| Order | Ticket | Where | Decision |
|---|---|---|---|
| **0 (first coder part)** | **EST-001** | **Current** `pipeline.py` answer append path | **Must fix now** — PD hole must not stay open during migration. Every `answer_text` through guard redact + size/count bounds before any LLM / persistence. Shared `pd_vectors.json`. |
| 1 (new mainline) | PRICE-001 spirit | New `units.yaml` / `types.yaml` | **Keys globally unique** and validated at load; composer/scorer resolve by unambiguous `unit_key` (and type key). Do **not** reintroduce lossy key-only maps. Legacy `catalog.yaml` not extended as mainline; if legacy path still callable, keep `(block_kind, key)` resolution or disable via CLI flag defaulting to composer. |
| 1 (new mainline) | EST-002 spirit | Tracked estimator/pricing config | Caps, ranks, code-added units, GPU sets, normalization → **immutable policy from YAML**; pure functions take injected policy. Document in `manuals/architecture.md`. |
| optional | EST-003 | New parallel steps if any | Deterministic collect order by input index. |
| skip as large rewrite | PRICE-001 / EST-002 full rewrite of old catalog path | — | Equivalents in new pipeline only, except EST-001 on current path. |

**Never reintroduce C-001:** any clarification / Q&A / judge / research user-derived text → `guard` redact before LLM.

## 7. Config (start; names refined by Coder)

| File | Role |
|---|---|
| `config/estimator/types.yaml` | 7 types + `free`; templates (skeleton unit keys); tag vocabularies; hard-node rules; KP materials defaults |
| `config/estimator/profile.yaml` | Extend for v5 gates / modality / mode (keep compatible load) |
| `config/estimator/questions.yaml` | Cap **5–6** interactive; arch priority; materials separate |
| `config/estimator/risks.yaml` | Closed risk catalog + emit predicates / thresholds |
| `config/estimator/stack_catalog.yaml` | Align to units / layers (extend, don’t invent libs) |
| `config/estimator/normalize_policy.yaml` or section in types/rates | EST-002: caps, ranks, code-added keys |
| `config/pricing/units.yaml` | Unit catalog: key, layer, kind fixed\|scalable, anchors, rate_class R1–R4\|org_*, when rules |
| `config/pricing/rates.yaml` | R1–R4 + org S/M/L; √ scale; risk reserve; buffer; calendar; min price; stages; **no global k_agent cut on new seeds** (effective hours in units) |
| `config/llm/` | Additive tasks: `estimate_classify` (or evolve `estimate_profile`), optional `estimate_modules`, `estimate_kp_slots` (IO/proposals), `estimate_risk_score` (optional), `estimate_kp_judge`; deprecate blocks/items as default |

Legacy `catalog.yaml` / blocks/items tasks: keep for regression until composer is default; mark deprecated in manuals.

## 8. KP judge eval

| Item | Rule |
|---|---|
| Fixtures | At least `drafts/kp_samples/{a,b,c}/tz.md` copied or referenced under `tests/fixtures/estimator/kp_samples/` (+ 2–3 synthetic TZs from walkthrough themes; **no** `docs/output.csv` free text in prompts) |
| Pipeline | estimate → KpDocument → render text → judge LLM |
| Judge input | Redacted TZ + **client-facing** KP text only (no internal hours tables, analog rows, unit dump) |
| Output | Structured scores (clarity, correspondence to TZ, missing important items) + short comments; schema in task YAML |
| Reports | Raw/run artifacts → `data/eval/results/kp_judge/<run_id>/` (ignored); tracked summary → `agent_docs/reports/test_stage_2a_v2.md` (aggregates, fixture ids, no PD) |
| PD | Judge inputs redacted; logs metadata only |

## 9. Exit criteria

### Phase 1

| # | Criterion |
|---|---|
| 1 | `scripts/dev/check.sh` green |
| 2 | EST-001 acceptance from `fix_cr001_estimator.md` proven by tests (pd_vectors on answers) |
| 3 | CLI produces KpDocument JSON + rendered text for samples a, b, c (composer path) |
| 4 | Hours/₽ never accepted from LLM; KP text has no per-module hour table |
| 5 | Risks: cosmetics-like case emits medicine-adjacent only when signal present; empty risks omit §4 |
| 6 | KP judge offline (canned) + live runnable on the 3 samples; report written |
| 7 | No new pip deps; assistant LLM paths unbroken (additive `src/llm` only) |

### Phase 2 (later)

| # | Criterion |
|---|---|
| 8 | Clarification re-run with redacted answers; question cap 5–6 |
| 9 | Research+search stub→real: abstract query only; draft persisted under ignored `data/estimator/rule_drafts/`; +30% / complex mode |

## 10. Masterplan deltas (for Architect / owner — do not edit masterplan here)

- S2a_v2: composer + units + R1–R4 + KpDocument plain-text + KP judge; S2b keeps API/SSE + jinja2 HTML.  
- D-006 refined: hours from units catalog + rate class, not LLM items × single rate × k_agent.  
- D-010: search off in Phase 1; Phase 2 research agent uses capped search.  
- D-020/021: Phase 1 `defer_in_kp` defaults; Phase 2 ask_now loop for arch questions.  
- Judge: optional in original S2 exit → **required** for KP quality in 2a_v2 eval.  
- New ignored folder `data/estimator/rule_drafts/` (Phase 2).  
- T-1 still open / deferred.

## 11. Defaults locked (no reopen)

- No Pydantic AI / LangGraph; additive `src/llm` only.  
- Phase 1 research stub; Phase 2 search.  
- Plain-text KP now; HTML later.  
- T-1 out.  
- CR sequencing as §6.  
- Rule drafts path: `data/estimator/rule_drafts/` (ignored, 0600-style ops later).  
- Contacts for KP from `content/site/contacts.md` / config mirror.

## 12. Open questions

**None blocking.** Proceed with §11 defaults. If Architect rejects masterplan delta list §10, Stage work still proceeds; Architect applies deltas in process (same as S2a).
