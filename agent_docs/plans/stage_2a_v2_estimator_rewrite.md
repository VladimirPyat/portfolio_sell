# Task — S2a_v2 estimator package rewrite (architecture)

Status: **INSTRUCTIONS_READY (Phase B)** · Updated: 2026-11-15  
Parent stage: `plans/stage_2a_v2.md` (product pipeline SSOT).  
Phase A architecture + Git strategy LOCKED (owner ✅). Phase B instructions written — see §11.

**Sources reconciled:**
- Independent review `reports/code_review_002_estimator.md` (PARTIAL rewrite) + hygiene CR-002 / `fix_cr002_estimator_quality.md`.
- Owner refinement: **all business-variable data in YAML/JSON**; code never embeds category/component/hours/rate catalogs; **never parse markdown** for rules; prompts = skeletons + **`PromptBuilder`** from `DomainCatalog` (§8).
- Owner correction: **`config/llm/` = providers (+ shared transport defaults) only**; scenario task bindings → `config/estimator/tasks/` (not next to `providers.yaml`).

Contracts: `estimate_pipeline.md`, `project_profile.md`, `scoring.md`, `kp_document.md`.  
Human intent only (not runtime): `drafts/stage_2a_classification_v5.md`, `drafts/stage_2a_estimation_rules.md`.

---

## 1. Rewrite decision (amended)

| Decision | Choice | Rationale |
|---|---|---|
| Scope | **PARTIAL rewrite** — controlled subsystem replacement behind stable external models | Independent review: tested seams exist (input redaction core, pricing hour curves/formatters, analogs aggregates, composer *idea*, frozen Pydantic configs). Full greenfield throws away regression value and raises PD/pricing risk. Flat incremental edits inside today’s `pipeline.py` / `profile_rules.py` / `config.py` shapes are **insufficient**. |
| Package shape | **Simplified A:** `domain/` ← `application/` ← `adapters/` (+ temporary `legacy/` during rewrite only). Merge enums+dataclasses into few domain modules (e.g. `models.py`). **No** `src/estimator/contracts/` package — human contracts stay in `agent_docs/contracts/`; runtime DTOs = module-internal (`schemas.py` / domain). Estimator does not own pricing/analogs/proposal schemas. | Owner lock Q1 2026-11-15; layered direction without ceremony. |
| Legacy | **Q3 LOCKED:** first quarantine whole current tree under `src/estimator/legacy/`; rewrite in domain/application/adapters; coder may **read** legacy as examples (no domain imports); **exit** = move `legacy/` → **`.trash/`** (never leave permanent). Blocks/items die with that move. | Owner 2026-11-15; trash path is `.trash/` (not “thrash”). |
| Correctness vs tidy | **Fix C-001…C-005 (EST2-001…005) as must-fix** before/during early migration; structure alone is not enough | Composer path currently underprices free/unmatched, fabricates stacks, dual policy, weak config validation, unsafe LLM I/O boundary. |
| Dataclasses | Internal VO/context = frozen dataclasses; wire/config/LLM = Pydantic | Dataclasses are **not** the goal — weak boundaries are. Prefer typed enums/VOs over “more dataclasses”. |
| Config SSOT | Business variables **only** in YAML/JSON; `DomainCatalog` + `PromptBuilder` | Owner refinement: no category/component/hours/rates in code; no runtime MD rule parse; complexity keys validated by code enums (§8). |

**Rejected:** “Throw away all of `src/estimator/`, keep only prompts+YAML unchanged.”  
**Rejected:** Greenfield-everything without Phase 0 golden freeze.  
**Rejected (as sole layout):** previous flat-only tree without inward dependency rule (may still flatten *files* inside `domain/` if tiny — package **direction** is mandatory).

---

## 2. Goal

1. Replace god-modules (`steps.py`, fat `pipeline.py`, procedural dual policy) with a **layered package** and injected ports.
2. Make composer the **only** product mainline; isolate legacy.
3. Close **EST2-001…005** (and fold CR-001 residuals PRICE-001 / EST-002 spirit) so estimates match contracts.
4. Align prompts/YAML/schemas — **adapt or discard** dormant assets; do not assume retention unchanged.
5. Preserve: facts-LLM / conclusions-code; hours from composer+`pricing`; gates before compose; PD redaction (extend EST-001 for `question_key` / safe serialization).
6. **Config SSOT (§8):** three owner layers (categories / components / units+rates) + supporting catalogs; `DomainCatalog` load path; `PromptBuilder` for prompt injection.

Out of scope (this task):
- S2b API/SSE/widget; Phase-2 live research+search (stubs + typed `needs_research` only).
- New pip deps; editing `.cursor/rules/*` (drafts under `agent_docs/drafts/` only).
- Rewriting hour-curve **algorithms** or analogs Jaccard (keep pure math in code; **coefficients/catalogs** move to YAML — PRICE2-001 folded into Config SSOT).

---

## 3. Asset classes — retain / adapt / discard

| Asset | Disposition | Notes |
|---|---|---|
| `input_prep.py` redaction + size caps for TZ/`answer_text` | **Retain** core; **adapt** for EST2-001 | Strict answer DTO; allow-list/`enum` + cap + redact `question_key`; JSON-serialize payload (no raw XML delimiter injection). |
| `PreparedEstimateInput` dataclass pattern | **Retain** | Extend with typed answers / serialization helper. |
| Pricing `unit_hours` / formatters / most pricing dataclasses | **Retain** algorithms (outside estimator) | Adapter in `adapters/pricing.py`; stage shares/calendar/reserve coeffs → pricing YAML (§8.3). |
| Analogs aggregate lookup / Jaccard | **Retain** | Via `adapters/analogs.py` port; no CSV text. |
| Composer *idea* (profile → units → score) | **Retain** | Rewrite composition outcome typing (`CompositionOutcome`, `needs_research`). |
| `types.yaml`, `units.yaml`, `rates.yaml`, `normalize_policy.yaml`, `risks.yaml` | **Adapt** | Useful domain data; need stricter schemas + referential validation (EST2-004); remove unused/dead keys or wire them. |
| `profile.yaml` vocabularies | **Adapt** | Close gaps for gates/channels/type_tags/integration_kind used by runtime. |
| `estimate_profile_v2.md` + task YAML | **Adapt** | Align fields/vocabs with strict DTO (LLM2-001); version bump. |
| `estimate_kp_slots_v1.md` / `estimate_modules` (+ task YAML) | **Implement / adapt this wave (Q6)** | Migrate bindings → `config/estimator/tasks/`; PromptBuilder injects catalog lists. Modules: gated by complexity / unmatched; separate LLM call(s), ≤1–2 catalog extras only. KP slots: mandatory typed texts (inputs/outputs/TZ-deviations/risk wording hooks) → `KpSlotPayload` / `build_kp_inputs`; composition root still calls proposal.fill (Q5). |
| `estimate_blocks*`, `estimate_items*`, `blocks.yaml`, `catalog.yaml` | **Discard after legacy quarantine + parity** | Do not copy into `domain/`. PRICE-001 residual dies with catalog or lossless `(block_kind,key)` if eval keeps legacy briefly. |
| `stack_catalog.yaml` (draft, legacy item keys) | **Discard as composer catalog** | Replace with composer unit/layer stack schema; **never** fabricate client stack (EST2-003 / C-002). |
| Classification / estimation rule drafts | **Retain as human intent only** | **Forbidden** as runtime input: code must not parse `.md` for rules. Author YAML from drafts by hand / offline tooling. |
| External `EstimateResult` / `Profile` wire shapes | **Retain** with mappers | May tighten inner typed fields over time; facade preserves callers. |
| Fat `steps.py` / dual `pipeline` / `normalize_items.py` as mainline | **Discard** (move to `legacy/` then delete) | |

---

## 4. Must-fix invariants (CR-002-ESTIMATOR CRITICAL → EST2)

These are **architecture invariants**, not polish. Phase B must schedule them in **migration Phase 1** (before large orchestration moves) unless owner explicitly defers a ticket (not recommended).

| ID | Source | Invariant |
|---|---|---|
| **EST2-001** | C-005 | Strict request DTO for answers; bound/allow-list/`enum` + redact **every** user-controlled string including `question_key`; safe serialization (prefer single JSON field); no unescaped delimiter injection. |
| **EST2-002** | C-001 | Typed `CompositionOutcome` with explicit `needs_research`; unmatched/`free` without meaningful domain units → `custom_unit` + complex/review flags; e2e test free/unmatched. |
| **EST2-003** | C-002 | Composer stack from validated unit/layer catalog only; **prohibit** synthetic `unit_<key>` / unrelated rationale fallback; load-time completeness (or explicit optional coverage). |
| **EST2-004** | C-003+C-004 | Typed rule schemas + referential validation; business sets/ranks/gates/GPU/complexity from config evaluators; fail fast on invalid/unused conflict; no silent `catalog_by_key` last-wins on any retained path. |
| **EST2-005** | C-005 | Strict nested Profile LLM DTO; validate all policy-driving fields (gates, channels, type_tags, …) against active type/config; drop/count unknowns honestly. |

**Also fold (same rewrite, not optional hygiene-only):**
- CR-001 **EST-002** / EST-Q-002 — config-owned limits; no magic `[:200]` copies.
- CR-001 **PRICE-001** — unique keys; legacy collision removed with catalog or lossless lookup.
- EST-Q / EST2-006…011 — layering, ports, proposal boundary, errors, legacy isolation (migration Phases 2–5).
- Hygiene EST-Q-001…005 map onto the same tree (skeleton = domain/application/adapters).

---

## 5. Target package layout — **Simplified A** (Q1 LOCKED)

Keep layered direction; **do not** over-engineer file ceremony; **do not** flatten into one god pile.

```text
src/estimator/
  __init__.py                 # public API: estimate + run_estimate aliases
  schemas.py                  # optional thin module-internal Pydantic wire DTOs
                              #   (EstimateResult, request/answer) — NOT a contracts/ tree
  domain/
    models.py                 # enums + frozen dataclasses / VOs in one (or few) modules
    profile.py                # derive / gate / type matrix (uses models)
    composition.py            # UnitPlan, CompositionOutcome, rule eval
    stack.py                  # typed stack plan (no fabrication)
    risks.py                  # SelectedRisk (not proposal.KpRisk)
    errors.py                 # domain error types (may fold into models.py if tiny)
    normalize.py              # EvidenceNormalizer / FactCoercer (optional file)
    catalog.py                # DomainCatalog aggregate (no I/O)
  application/
    service.py                # composer use case; no file I/O / KP render (Q5)
    ports.py                  # ProfileClassifier, Pricer, AnalogProvider, …
    policies.py               # clarification / research; when modules-polish is allowed
    prompt_builder.py         # PromptBuilder: skeleton + DomainCatalog → vars
    kp_inputs.py              # build_kp_inputs → typed slot payload + risk texts (Q6)
                              #   composition root passes this into proposal.fill
  adapters/
    llm_profile.py
    input_prep.py
    analogs.py                # adapt to analogs package types — do not redefine them
    pricing.py                # adapt to pricing package types — do not own rate schemas
    config_loader.py          # YAML → DomainCatalog (estimator-owned slices only)
                              # NO proposal fill/render adapter (Q5 LOCKED — composition root only)
  legacy/                     # TEMPORARY quarantine of pre-rewrite tree (Q3)
    …                         # read-only examples during rewrite; no domain imports
                              # EXIT: mv entire legacy/ → .trash/ (no permanent legacy/)
```

**Rules:**
- Dependency: `domain` ← `application` ← `adapters`. Domain never imports `llm` / `proposal` / loaders / settings / **`legacy`**.
- **No `src/estimator/contracts/`** — human/agent contracts live in `agent_docs/contracts/` only. Runtime types the package needs = `domain/models.py` and/or thin top-level `schemas.py`.
- Estimator owns **only** estimator-used types/config slices; pricing / analogs / proposal schemas stay in those packages (ports + adapters).
- Merge enums + dataclasses — **not** a separate enums package/tree for ceremony.
- **No permanent `legacy/`** after rewrite exit (Q3).

### 5.1 Reusable patterns from current estimator (description only — not copy-paste)

Coder may **consult** these ideas when Phase B instructions say so. Re-implement under Simplified A + Config SSOT; do **not** paste old modules into `domain/`.

| Keep as idea | Meaning |
|---|---|
| `input_prep` flow | prepare → redact TZ + each answer → caps → structured prepared input (EST-001 spirit; extend for question_key / safe serialize — EST2-001) |
| Composer idea | category/type skeleton + tag rules → units → pricing; **no** LLM hours |
| Fact shape | `{value, confidence, evidence}` with config-capped evidence |
| Config load | fail-fast load + frozen Pydantic models / referential checks |
| Logging | metadata-only (sizes, timings, codes) — never raw TZ / answers |
| Pricing curves | `unit_hours` / formatters stay in `pricing/` — estimator uses adapter |

**Not patterns (do not copy):** god `steps.py`; dual composer+legacy pipeline in one orchestrator; fabricated stack fallback; `research_stub` early-return that skips `custom_unit`; hard-coded `normalize_items` preference tables; scattered magic `200` / isinstance truncates.

**Mapping from prior sketches:**

| Old sketch | Simplified A home |
|---|---|
| `facade` / thin `pipeline` | `application/service.py` + `__init__` aliases |
| `llm_steps` | `adapters/llm_profile.py` |
| `normalize` / GatePolicy / Deriver | `domain/normalize.py`, `domain/profile.py`, `application/policies.py` |
| `compose` / `stack` / `risks` | `domain/composition.py`, `stack.py`, `risks.py` |
| `schemas.py` / proposed `contracts/` | thin `schemas.py` or `domain/models.py` — **not** `contracts/` |
| `config.py` mega-loader | `adapters/config_loader.py` (estimator slices; pricing/analogs loaders stay in-home packages over time) |
| dual / current tree | quarantine → `legacy/` first; exit → `.trash/` (Q3) |

**Call graph (composer mainline):**

```text
public estimate / run_estimate
  → validate request (module schemas / models)
  → adapters.input_prep (EST-001 + EST2-001)
  → application.EstimateService
       → port ProfileClassifier (adapter llm_profile)
       → domain normalize + gate / derive
       → domain compose (catalog units) → CompositionOutcome
       → [if policy allows: high complexity / unmatched]
            separate LLM modules polish: ≤1–2 **catalog** extras only
            (no hours; no off-catalog keys; else research/custom_unit path)
       → research stub if needs_research
       → domain stack (validated catalog only)
       → port Pricer / AnalogProvider
       → domain RiskSelector
       → LLM/code kp_slots → typed KpSlotPayload (inputs/outputs/TZ-deviations/risk hooks)
       → questions policy
       → build_kp_inputs (application) — payload for proposal; **not** fill/render
  → EstimateResult (+ kp_inputs / slot payload fields)
composition root (dev.eval / future api)
  → proposal.fill / render using estimator kp_inputs (Q5 — outside estimator)
```

---

## 6. Types split (unchanged intent, sharper wording)

| Layer | Tech | Examples |
|---|---|---|
| Wire / LLM / YAML load | **Pydantic** (strict nested; prefer `extra=forbid` on internal DTOs) | requests, LLM outs, `EstimateResult`, config schemas |
| Domain VO / outcomes | **frozen dataclasses** + **enums** | `CompositionOutcome`, `GateDecision`, `SelectedRisk`, `StepContext`, `UnitKey` |
| Ports | Protocol / ABC | `ProfileClassifier`, `Pricer`, `AnalogProvider` |

Limits live once on validated config / `NormalizeLimits` — never scattered `len(x) > 200`.

---

## 7. Migration phases (0–6) — independently testable

Aligned with CR-002-ESTIMATOR + **Q3 legacy mechanic**. Phase B instructions will slice coder parts along these lines. **No src moves until Phase B** (this section is plan only).

### 7.0 Legacy mechanic (Q3 LOCKED)

1. **First (rewrite kickoff):** move the **whole current** `src/estimator/` implementation into `src/estimator/legacy/` (quarantine package). New Simplified A package grows beside it (`domain/`, `application/`, `adapters/`, public `__init__`).
2. **During rewrite:** new code is the product path. Coder **may read** successful legacy modules as **examples** when instructions say so (read-only reference). **Forbidden:** `domain` (or application) importing `legacy`.
3. **End of rewrite (exit):** `mkdir -p .trash && mv src/estimator/legacy .trash/` (normalize name: **`.trash/`**, never “thrash”). No permanent `legacy/` in mainline. Blocks/items path and related YAML/prompts die with that move.

### 7.1 Phases

| Phase | Focus | Exit sketch |
|---|---|---|
| **0 Freeze + quarantine** | Move current tree → `legacy/`; semantic goldens (types + free/unmatched + PD + stack + risks + price/term + failures); config-validation + question-key privacy tests; keep PD vectors / unit-hour / formatter tests | Goldens exist; legacy quarantined; known gaps documented |
| **1 Correctness** | EST2-001…005 on new/adapted path; typed errors; adapt profile prompt/schema; **new** composer stack config | Free gets `custom_unit`; no fabricated stack; strict I/O; load-time config fails on bad rules |
| **2 Domain beside** | models/VOs; YAML → `DomainCatalog`; pure derive/compose/stack/risk | Domain unit tests without LLM; no legacy imports |
| **3 Orchestration** | `application/service` + ports; facade `estimate`/`run_estimate`; **no** KP fill in estimator (Q5) | Composer path uses service; check.sh green; KP only at composition root |
| **4 Prompts + modules/slots (Q6)** | Strict profile + PromptBuilder; **implement** `estimate_modules` (gated) + `estimate_kp_slots` (mandatory texts); task YAML under `config/estimator/tasks/` | Both wired; manuals match; ≤1–2 catalog extras; kp_inputs produced for proposal |
| **5 Drop legacy** | Snapshot if needed; **`mv legacy/ → .trash/`** | No `src/estimator/legacy/`; blocks/items gone |
| **6 Docs / telemetry** | Contracts/manual = implemented only; metadata-only stage timings | Manuals not overclaim |

**Order:** EST2-001…005 (Phase 1) **before** large orchestration (Phase 3), per Q2. Quarantine (7.0 step 1) can run at Phase 0 kickoff.

---

## 8. Config SSOT inventory

### 8.1 Principle

| May live in code | Must live in YAML/JSON/**CSV** (tracked config) |
|---|---|
| Generic evaluators (match rule, interpolate anchors, √/power curve **formula**) | Category / component / unit catalogs; hours; rates; ranks; caps |
| Protocol enums validating **allowed keys** (e.g. complexity class `R1`…`R4`, `org_s`…) | Which keys appear on which records; numeric coefficients |
| `PromptBuilder` algorithm (format/inject) | Closed lists injected into prompts |
| Transport retry / JSON fence mechanics | Business decline reasons, stack titles, risk text keys |
| File format parsers (CSV/YAML → same models) | One format **per file**; loader normalizes to DomainCatalog |

**File formats (Q8 lock):**
- **Flat tabular** catalogs may be **CSV or YAML** — code must not care after load (same Pydantic/dataclass models / JSON-serializable DomainCatalog).
- **Prefer CSV for `categories`** (owner default; spreadsheet-friendly). Other flat tables (e.g. components) may use CSV if clearer.
- **Nested/complex** configs stay **YAML**: tag `when:` rules, rates maps, `normalize_policy`, derived/KP-mode rule trees, task bindings.
- One format per file; referential validation at load; **no markdown** as runtime policy.

**Forbidden:**
- Hard-coded category lists, component catalogs, hour tables, rate tables in Python.
- **Parsing markdown** (`classification_v5.md`, estimation rules `.md`) at runtime for policy.
- Enum / vocabulary **lists** hard-coded inside prompt `.md` prose — prompts are **skeletons**; values come from `DomainCatalog` via `PromptBuilder`.
- Fabricating client stack / inventing units not in catalog (EST2-002/003).
- Separate `type_matrix.yaml` (Q8 — modality/mode live **on** category rows).

Human drafts under `agent_docs/drafts/` remain **authoring intent**; runtime SSOT = structured files below (seeded from drafts during rewrite, not loaded as markdown).

### 8.2 Owner’s three layers (required)

| Layer | Draft file(s) (names provisional) | Record sketch | Notes |
|---|---|---|---|
| **1. Classification categories** | **`config/estimator/categories.csv`** (preferred) or `.yaml` — absorbs gates + project types | `id`/`key`, `description_short`, **`is_rejected`**, **`modality`**, **`mode`** (on each row — Q8), template/component refs, tag vocab refs, decline `copy_key` | If `is_rejected` → **immediate decline**, no decompose. One catalog; adding a refused type = new row only. No separate type_matrix file. |
| **2. Decomposition / components** | `config/estimator/components.csv` **or** `.yaml` (flat OK as CSV) | `key`, title, `allowed_categories` (list **or** sentinel **`all`**), optional layer/kind | Empty/omitted `allowed_categories` → **no** categories. Explicit `all` for universal. Complexity keys = code enums. |
| **3. Unit rates / work modules** | `config/pricing/units.yaml` + **`config/pricing/rates.yaml`** (YAML — nested maps/anchors) | Unit: `key`, `components[]`, `scalable`, `measure`, scale/anchors; Rates: R1–R4 / org + policy coeffs | Separate `rates.yaml`. Unique unit keys (PRICE-001). |

Migration of today’s `types.yaml` / `profile.yaml` type lists → layer 1 CSV/YAML; composer skeletons → category→component→unit links; legacy `catalog.yaml` / `blocks.yaml` → discard with legacy.

### 8.3 Supporting catalogs (Planner add-ons — agree with owner gaps)

| Concern | Draft file(s) | Why |
|---|---|---|
| **Modality × mode → category** | **On each category row** (`modality`, `mode` fields) — **no** `type_matrix.yaml` (Q8 LOCKED) | Humans see modality + mode + category together; derive/type matrix = filter/match over catalog rows. |
| **Tags / modifiers vocab + tag→unit rules** | `config/estimator/tags.yaml` (vocab) + rules in `components.yaml` / `units.yaml` `when` **or** `config/estimator/tag_rules.yaml` | PD, volume, deployment, accuracy, latency, channels, integrations — closed lists for LLM + composer. |
| **Stack options** | `config/estimator/stack.yaml` (**new**; replace draft legacy `stack_catalog.yaml`) | Keyed by **composer unit and/or component** — never legacy item keys; reviewed titles/rationales; no synthetic fallback (EST2-003). |
| **Risks** | `config/estimator/risks.yaml` (adapt) | Explicit any/all/weighted evidence rules (RISK2-001); emit keys → copy via `copy_key`. |
| **Decline / reply copy keys** | Keys in `categories.yaml` / small `config/estimator/copy_keys.yaml`; Russian strings in `content/site/` (or existing content SSOT) | Config holds keys only; no long Russian marketing copy in estimator YAML if content/ already owns site copy. |
| **Normalize limits** | `config/estimator/normalize_policy.yaml` (+ estimate caps in `config/app.yaml` profile) | Evidence max chars, answer caps, `llm_extra_cap`, channel/integration caps — **single named source** → `NormalizeLimits`. |
| **Hard-node / KP-mode rules** | Typed tables in `categories.yaml` section or `config/estimator/derived_rules.yaml` | Thresholds, sensitive-PD, free/custom_unit → `complex_conditions`; no Python fallback sets. |
| **Pricing policy coeffs** | `config/pricing/rates.yaml` and/or `config/pricing/policy.yaml` | Calendar (h/day, days/week), stage shares, risk-reserve %, buffers, min price — not literals in `score_units.py`. |
| **Questions** | `config/estimator/questions.yaml` | Cap, arch priority, materials checklist keys. |
| **Estimator LLM task bindings** | **`config/estimator/tasks/*.yaml`** (or one `tasks.yaml`) — **not** under `config/llm/` | Per-scenario: prompt file path, provider/model **override**, temperature/retries/timeout overrides. Resolves provider via `config/llm/providers.yaml`. Taxonomy stays in categories/components/units. |
| **Prompt skeletons** | `src/llm/prompts/estimate_*.md` | Algorithm/instructions only; placeholders for injected JSON/lists from `PromptBuilder`. |
| **LLM infrastructure** | `config/llm/providers.yaml` (+ optional shared defaults file) | **Only** base_url, default model, `api_key_env`, shared retries/timeouts style — **no** scenario catalogs. |

### 8.3a `config/llm/` vs scenario task bindings (Q10 LOCKED)

| Location | Allowed content | Forbidden |
|---|---|---|
| `config/llm/` | `providers.yaml`; optional shared transport defaults only | **Any** scenario/agent task YAML; taxonomy; hours |
| `config/estimator/tasks/` | All `estimate_*` product + eval: profile, modules, kp_slots, **kp_judge**, **prelabel**; blocks/items discarded with legacy | Provider registry duplicates |
| `config/assistant/tasks/` | `assistant_classify`, `assistant_answer`, **`smoke_*`** (default home for smoke) | Estimate tasks; provider secrets |
| `src/llm/prompts/` | Skeleton markdown (assistant_* + estimate_*) | Hard-coded closed enum lists in prose |

**Migration:**  
- `config/llm/estimate_*.yaml` → `config/estimator/tasks/` (adapt profile/modules/kp_slots; judge/prelabel stay here; blocks/items → discard with legacy).  
- `config/llm/assistant_*.yaml` + `smoke_*.yaml` → **`config/assistant/tasks/`**.  
- `config/llm/` left as **lower layer only** (providers + optional shared defaults).

Factory: task name → domain task dir (`estimator/tasks` or `assistant/tasks`) → `provider` key → `config/llm/providers.yaml`. Keys only in env.

### 8.4 Load path — `DomainCatalog` + `PromptBuilder`

```text
config/estimator/*.yaml          ─┐
config/estimator/tasks/*.yaml    ─┤  (task bindings: prompt path + model overrides)
config/pricing/*.yaml            ─┼→ adapters.config_loader / task registry
config/app.yaml (caps)           ─┤
config/llm/providers.yaml        ─┘  (infra only; referenced by task.provider)
                                  ▼
                     DomainCatalog (+ TaskBinding views)
                                  │
          ┌───────────────────────┼───────────────────────┐
          ▼                       ▼                       ▼
   domain evaluators      application.PromptBuilder   adapters.llm_profile
   (gate/compose/stack)   skeleton.md + catalog       task binding → provider
                          → closed lists / schema       + builder output → LLM
```

- **Loader** (`adapters/config_loader.py`): Pydantic parse → referential checks (EST2-004) → build `DomainCatalog`; fail fast on unknown complexity keys, dangling unit refs, missing stack coverage, rejected-category without `decline_copy_key`, etc.
- **`PromptBuilder`** (`application/prompt_builder.py` or adapter): inputs = prompt skeleton path (from **task binding**) + slice of `DomainCatalog`. **No** private hard-coded enum lists inside the class beyond protocol constants.
- Domain functions receive **narrow policy views** from `DomainCatalog`, not a god `EstimatorConfig` dumping three packages (EST2-009 direction).

### 8.5 Relation to EST2 / migration

- EST2-004 is the enforcement gate for this inventory.
- Phase 0–1: schemas for layers 1–3 + stack + limits; relocate **all** scenario task YAML out of `config/llm/` (estimator + assistant).
- Phase 2+: evaluators read only `DomainCatalog`.
- Modules/slots: implement this wave (Q6); blocks/items discard with legacy→`.trash/`.

### 8.6 Folders

- **`config/estimator/tasks/`** — estimate scenario bindings (tracked).
- **`config/assistant/`** + **`config/assistant/tasks/`** — assistant + smoke scenario bindings (tracked; new Project folders rows).
- Other estimator/pricing catalogs as in §8.2–8.3 (CSV/YAML).
- `src/estimator/{domain,application,adapters}/` + temporary `legacy/` → exit `.trash/` (§7.0). **No** `contracts/` subpackage.
- No secrets in YAML.

---

## 9. Phase A decisions — all LOCKED

### 9.1 Compact summary (owner ✅ → Phase B)

| # | Lock |
|---|---|
| Config SSOT | Categories / components / units+rates in structured files; PromptBuilder; no MD rule parse; DomainCatalog |
| **1** | Simplified A: `domain/` ← `application/` ← `adapters/`; merge models; no `src/estimator/contracts/` |
| **2** | EST2-001…005 before large orchestration moves |
| **3** | Quarantine current tree → `legacy/`; read as examples; exit `mv → .trash/` |
| **4** | Public API aliases: `estimate` + `run_estimate` |
| **5** | KP fill/render outside estimator; estimator builds `kp_inputs` |
| **6** | Implement modules (gated ≤1–2 catalog) + kp_slots (mandatory texts) this wave |
| **7** | `allowed_categories`: `all` or explicit list; empty = none |
| **8** | modality+mode on category row; prefer `categories.csv`; flat CSV\|YAML; nested YAML |
| **9** | Separate `config/pricing/rates.yaml` |
| **10** | Scenario tasks out of `config/llm/`: **`config/assistant/tasks/`** (assistant + smoke); **`config/estimator/tasks/`** (all estimate_* incl. judge/prelabel); llm = providers only |
| **11** | Draft `backend-coding.mdc` OK; Phase B instructions still spell hygiene per module |

### 9.2 Detail table

| # | Topic | Decision |
|---|---|---|
| **1** | Package tree | **Simplified A** — §5. |
| **2** | Migration order | EST2-001…005 **before** large moves. |
| **3** | Legacy | Quarantine → `legacy/`; exit → `.trash/`; §5.1 patterns. |
| **4** | Public API | `estimate` + `run_estimate` aliases. |
| **5** | KP | Fill/render at composition root; estimator produces `kp_inputs`. |
| **6** | modules + kp_slots | Both this wave; gated modules; mandatory slot texts. |
| **7** | `allowed_categories` | `all` sentinel; empty/omitted = none. |
| **8** | modality + format | On category row; prefer CSV for categories. |
| **9** | Rates | Separate `rates.yaml`. |
| **10** | Task YAML homes | **B:** `config/assistant/tasks/` + `config/estimator/tasks/`; `config/llm/` providers only. |
| **11** | Coding rule draft | Yes under drafts; not sufficient alone for Phase B. |

**OPEN:** none. Phase B instructions ready (§11). Work on branch `refactor/estimator-rewrite`; do not merge `fix/cr001-llm-api` until rewrite lands (§13).

---

## 10. Exit criteria (later Phase B)

| # | Criterion |
|---|---|
| 1 | Package matches §5 **Simplified A**; no fat `steps.py`; no `src/estimator/contracts/` |
| 2 | EST2-001…005 proven by tests (incl. free/`custom_unit`, no synthetic stack, question_key, strict tags) |
| 3 | `scripts/dev/check.sh` green |
| 4 | Composer goldens a/b/c + free/unmatched; EST-001 PD vectors still hold |
| 5 | `src/estimator/legacy/` moved to **`.trash/`**; no permanent legacy; blocks/items gone; manuals/contracts match **implemented** capabilities |
| 6 | No new pip deps; pricing curves / analogs algorithm retained behind adapters |
| 7 | Config SSOT (§8): categories/components/units(+rates) → `DomainCatalog`; no MD rule parse; `PromptBuilder` injects closed lists; no business catalogs in code |
| 8 | `config/llm/` = providers only; `config/estimator/tasks/` + `config/assistant/tasks/` hold all scenario bindings; blocks/items discarded with legacy |
| 9 | Q6: `estimate_modules` gated + `estimate_kp_slots` produce kp_inputs; composition root fills/renders KP; no off-catalog module keys without research path |

---

## 11. Phase B instructions (READY)

Run order on branch **`refactor/estimator-rewrite`**:

1. `agent_docs/instructions/coder_2a_v2_rw_0_freeze_goldens.md` — quarantine + goldens  
2. `agent_docs/instructions/coder_2a_v2_rw_1_correctness.md` — EST2-001…005  
3. `agent_docs/instructions/coder_2a_v2_rw_2_domain_ports.md` — Simplified A + DomainCatalog + PromptBuilder + Config SSOT + task dirs  
4. `agent_docs/instructions/coder_2a_v2_rw_3_prompts_legacy.md` — modules + kp_slots → kp_inputs; KP outside; legacy → `.trash/`  
5. `agent_docs/instructions/tester_2a_v2_rw.md` — after Coder `READY_FOR_TEST`

Optional draft: `agent_docs/drafts/cursor_rules/rules/backend-coding.mdc` (PROC-Q-001) — human copies into `.cursor/`; **not** a substitute for per-module hygiene in coder files.

Do **not** merge `fix/cr001-llm-api` until rewrite merges (§13).

---

## 12. Relation to masterplan

No masterplan edit. Remains under S2 / S2a_v2. Architect may later note “estimator package rewrite” in open points if desired.

---

## 13. Git / merge strategy (owner process lock)

**Do not** create rewrite branches or merge to master from this Phase A doc alone — Coder/owner execute when Phase B starts. Agents: no force-push; no merge without owner direction.

| Track | Branch (suggested) | Rule |
|---|---|---|
| CR-001 llm + api | `fix/cr001-llm-api` | **Do not merge to master now.** First review working tree / PR against `agent_docs/contracts/` (esp. `llm_layer.md`, `http_api.md`); update contracts if code is correct and contracts drift. **Merge only after** the estimator rewrite has landed (or an owner-explicit sequence that places rewrite first). |
| Estimator rewrite | `refactor/estimator-rewrite` (alt: `fix/estimator-rewrite`) | All Phase B / rewrite work happens on this **dedicated** branch so master (or the current recoverable ugly-but-running tree) stays recoverable. When Phase B starts: move uncommitted estimator WIP onto this branch (commit or stash→checkout→apply — owner/Coder). Do **not** develop the rewrite on `fix/cr001-llm-api`. |
| Master / mainline | — | Remains the recovery baseline until rewrite is reviewed and merged; then CR-001 llm/api can follow. |

**Merge order (default):** (1) finish + merge **estimator rewrite** branch → (2) re-check / merge **`fix/cr001-llm-api`** (contracts aligned) → master. Owner may re-sequence explicitly.

**Phase B instructions:** written (§11). Parent creates `refactor/estimator-rewrite` after commits; Coder runs parts 0→3 on that branch.
