# Contract: estimate pipeline (estimator → analogs → pricing → proposal)

Status: REFINED in stage 2a_v2 estimator rewrite Phase B instructions (Planner 2026-11-15) · was Phase A amended · was REFINED in stage 2a_v2 · was REFINED in stage 2a · was DRAFT (Architect v1.2.1; v1.3 note).

Changelog:
- v1.3 — CTA target is the site lead form (D-023), not Bitrix (D-027); `bitrix` stays only as a possible analog **tag**.
- **S2a** — pipeline rebuilt for stability: profile (facts) → code rules → blocks → work items per block → code stack + scoring; analysis / architecture free text removed; clarification = price-sensitivity questions **after** the full estimate (replaces LLM-generated `questions[]`); web search off in S2a; S2 split into S2a (core + CLI + eval / calibration) and S2b (API / SSE, answer round, writer, КП HTML / plain text). Details → `project_profile.md`, `scoring.md`.
- **S2a_v2** — mainline becomes **composer + units** (type template + tag rules); blocks/items LLM decomposition deprecated as default; fill **KpDocument** + deterministic plain-text render (`kp_document.md`); Phase 1 research stub / Phase 2 research+search + clarifications loop; **EST-001:** every clarification answer redacted before LLM; KP judge eval (dev) on TZ + rendered KP only.
- **S2a_v2 estimator rewrite (Phase A DRAFT)** — same step table and owners; **internal** `src/estimator/` layout becomes facade + thin pipeline + `llm_steps` / `normalize` / `policy` / `compose` (see `plans/stage_2a_v2_estimator_rewrite.md`). Boundary types: Pydantic for LLM JSON + `EstimateResult`; stdlib dataclasses for step context / policy inputs. No change to step order, modes, or pricing ownership.
- **S2a_v2 estimator rewrite (Phase A amended)** — **PARTIAL** rewrite: `domain/` ← `application/` ← `adapters/` (+ temporary `legacy/` → `.trash/`). Must-fix EST2-001…005. Details → `plans/stage_2a_v2_estimator_rewrite.md`.
- **Phase A Q5/Q6 lock:** KP **fill/render** outside estimator (composition root); estimator produces typed **kp_inputs** / slot texts. **`estimate_modules`** + **`estimate_kp_slots`** implemented this wave (modules gated by complexity/unmatched; ≤1–2 catalog extras; slots mandatory for usable КП). Task bindings under `config/estimator/tasks/`.

## Purpose
Turn a redacted ТЗ into a preliminary estimate and client КП text whose structure and numbers are reproducible: the LLM extracts facts / tags / short slot texts from closed lists; **code** composes units, chooses stack, computes hours and price, selects risks, and assembles КП from JSON. Modes change UX and render shape only — never pricing rules (D-006).

## Steps

| # | Step | Owner | Phase | Output |
|---|---|---|---|---|
| 0 | guard: redaction, size cap; **redact each clarification `answer_text`** (EST-001) | `guard` | 1 | redacted ТЗ (+ redacted Q&A) |
| 1 | classify / facts (LLM) | `estimator` | 1 | type, tags, IO/risk signals (`ProfileFacts` v5) |
| 2 | profile rules: derived fields, hard nodes, gate | `estimator` | 1 | `Profile`; `decline` → stop |
| 3 | optional modules/tags polish (LLM, capped) | `estimator` | 1 | scale params / ≤2 extra unit keys |
| 4 | **composer** (code): type template + tag rules → units | `estimator` | 1 | `UnitPlan` |
| 4r | research | `estimator` | 1 stub / 2 full | `custom_unit` / `rule_draft` or draft rule |
| 5 | stack rules by units / layers | `estimator` | 1 | `Stack` |
| 6 | scoring (units × R-class) | `pricing` | 1 | `Estimate` (internal hours; client term/price strings) |
| 7 | analog self-check (optional, internal) | `analogs` + `pricing` | 1 | flags |
| 7a | risk gate (catalog; emit if probable) | `estimator` / `pricing` | 1 | `risks[]` |
| 7b | questions + defaults | `pricing` / `estimator` | 1 | `arch_questions[]`, `open_questions[]` |
| 7c | `ask_now` answer round → re-run from 1 | `estimator` + `api` | **2** / S2b | final estimate |
| 8 | fill `KpDocument` (code + capped LLM slots) | `proposal` / `estimator` | 1 | `KpDocument` |
| 9 | render plain text (code); HTML Jinja → S2b | `proposal` | 1 / S2b | text / HTML |

**Deprecated as mainline (S2a legacy):** `estimate_blocks` / `estimate_items` over `catalog.yaml`. May remain callable behind an explicit flag until removed; default CLI = composer.

S2a_v2 entry: CLI (`python -m dev.eval estimate …` and/or `estimate-kp`) → JSON `EstimateResult` + `KpDocument` + rendered text. Library entry: `estimator` facade (`run_estimate` / current `estimate` — rename TBD in rewrite plan open questions).

### Internal package (rewrite) — not a new product step
Dependency direction: `estimator.domain` ← `application` ← `adapters`. Domain owns gate/derive/compose/stack/risk outcomes (`CompositionOutcome`, `SelectedRisk`, …) and must not import `llm` / `proposal` / loaders. Application service sequences ports; adapters wrap LLM, pricing, analogs, config load, proposal mapping. Legacy blocks/items live only under `legacy/` until removed. Limits from tracked config / named limits objects — never scattered magic numbers. Composer stack must come from a validated unit/layer catalog — **never** synthesize client-facing stack rows.

### Composer (step 4)
Input: `Profile` (type + tags + derived) + optional LLM extras (`≤ 2` catalog unit keys, or `≤ 8` if `free`). Output: ordered units `{key, scale_param?, volume?, source: template|tag|llm_extra|custom|code}`. No hours in this step. Unmatched domain → research stub (Phase 1) or research agent (Phase 2) per `scoring.md` / estimation rules.

### Clarification answers (EST-001)
Every `answers[]` entry: server-side PD redaction + explicit max count/length + safe delimiter join **before** any LLM call or persistence. Shared vectors: `tests/fixtures/pd_vectors.json`. Never log raw answer text.

### Stack (step 5)
Pure rules over profile modifiers + units. First match; ≤ 2 options («либо / либо»). Client-tech verdicts (`rag_trap`, etc.) unchanged in spirit.

## Output — `EstimateResult`
`{status, decline_reason?, profile, units[], stack, estimate, kp: KpDocument?, kp_text?, questions[], open_questions[], risks[], flags[], clarification_policy, output_format, clarification_rounds_used, meta}`. Internal hours stay in `estimate`; client fields only via `kp` / `kp_text`. Never analog rows (D-007).

## Modes (D-020) — wire contract unchanged
| Axis | Values | Notes |
|---|---|---|
| `clarification_policy` | `ask_now` / `defer_in_kp` | Phase 1 default path = defaults + open questions; Phase 2 / S2b wire `ask_now` |
| `output_format` | `html_blank` / `plain_text` | Phase 1 ships `plain_text` from KpDocument; `html_blank` S2b |

## LLM tasks (llm-wrapper-design) — additive
| Task YAML | Role | Phase |
|---|---|---|
| `estimate_profile` / `estimate_classify` | facts, type, tags, IO/risk signals | 1 |
| `estimate_modules` | gated polish: ≤1–2 **catalog** extras after compose (high complexity / unmatched only) | 1 (this wave) |
| `estimate_kp_slots` | mandatory short texts → kp_inputs (inputs/outputs/TZ-deviations/risk hooks); fill/render still outside | 1 (this wave) |
| `estimate_risk_score` (optional) | applicability per risk key | 1 |
| `estimate_kp_judge` | eval only: scores on TZ+KP text | 1 (dev) |
| `estimate_research` | draft rule from abstract search | 2 |
| legacy `estimate_blocks` / `estimate_items` | deprecated default | — |

No Pydantic AI / LangGraph. Do not break assistant tasks.

## Client-facing rules
Never disclose fl.ru / order base; no analog descriptions; LLM never emits ₽ or hours into slots (post-check); `decline` → fixed text + lead form; CTA = lead form (D-023); KP risks only if probable; no internal reasoning in KP fields (`kp_document.md`).

## Errors
Schema violation after one repair → `provider_unavailable`. Provider down → whole estimate fails. Composer with zero units after stub → `custom_unit` + complex mode or `review_flag`. Empty analogs → `confidence = low`.

## Success check
Offline: composer on fixtures a/b/c; gate paths; EST-001 answer redaction; KpDocument validate + render golden; no ₽/hours from LLM; no search in Phase 1 happy path. Live: one TZ end-to-end + KP judge on 3 samples. Phase 2: clarification re-run; research abstract query only.

## Open points
SSE / answer-round wire (S2b); jinja2 HTML from same KpDocument (S2b); delivery of analog index (S3); T-1 references (deferred).
