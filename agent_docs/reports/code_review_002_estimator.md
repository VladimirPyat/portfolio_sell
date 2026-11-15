# Code Review CR-002 — Estimator Architecture and Clean Code

## Scope, independence, and verdict

- Review-ID: **CR-002-ESTIMATOR** (independent variant requested by filename). The initial report scan found only CR-001; a concurrent uncommitted `code_review_002.md` appeared during this review. It was read for independence checking and not modified or overwritten.
- Scope: the current uncommitted working tree, with every Python file under `src/estimator/`; the estimator-facing parts of `src/pricing/`, `src/analogs/`, `src/llm/`, proposal fill/schema, tracked estimator/pricing/LLM configuration, all requested estimator/pricing tests, the two requested pipeline/live tests, relevant contracts, the architecture manual, CR-001, and its estimator fix ticket.
- Method: traced the actual composer and legacy control/data flows, then checked architecture, policy ownership, data models, error propagation, privacy, observability, configuration integrity, tests, and contract drift. This is an independent review; CR-001 findings were re-verified rather than inherited.
- Verification: `uv run --locked pytest tests/unit/estimator tests/unit/pricing tests/integration/test_estimate_pipeline.py -q -m "not live and not live_mail"` → **87 passed**. Passing tests do not cover the critical paths identified below.
- Verdict: **FAIL**
- Counts: **CRITICAL 5 · IMPORTANT 8 · NICE-TO-HAVE 4**

The verdict follows `review-process.mdc`: any CRITICAL finding requires FAIL. Linter-owned issues are excluded.

## Executive conclusion and rewrite decision

**Rewrite decision: PARTIAL.**

A whole-package rewrite that keeps only prompts and YAML is not justified. There is reusable, tested logic with good seams: input redaction/caps, strict external result/profile schemas, deterministic unit-hour curves and formatters, analog aggregate lookup, most pricing dataclasses, and the high-level composer idea. Replacing all of this at once would create unnecessary pricing/privacy regression risk.

However, incremental edits inside the current `pipeline.py`/`profile_rules.py`/`config.py` shapes are also insufficient. The application orchestration, profile policy, unit composition, stack planning, configuration schema, and legacy compatibility code need a **controlled subsystem replacement behind existing external models**. The current composer path is not merely untidy: its free-type fallback is ineffective, its stack output is fabricated for almost every unit, several contract steps are absent, and important policy/config shapes are stringly typed and only partially validated.

Do **not** assume prompts/configs can be retained unchanged:

- `estimate_profile_v2.md` can be adapted, but its fields and vocabularies do not match the runtime schema/config completely.
- `estimate_kp_slots_v1.md` is not invoked by the runtime composer path and needs a typed output contract before adoption.
- `estimate_blocks*`, `estimate_items*`, `blocks.yaml`, `catalog.yaml`, and the legacy half of `stack_catalog.yaml` belong to the deprecated pipeline and should be removed after parity/rollback criteria, not copied into the target.
- `types.yaml`, `units.yaml`, `rates.yaml`, `normalize_policy.yaml`, and `risks.yaml` contain useful domain data, but require stricter schemas, referential validation, and policy cleanup before being treated as retained assets.
- `stack_catalog.yaml` explicitly says “draft” and contains legacy item keys; it is unsafe to retain as the composer stack catalog.

## Actual architecture map and end-to-end flow

### Current module responsibilities

| Module | Actual responsibilities | Direct dependencies / boundary notes |
|---|---|---|
| `input_prep.py` | Size checks, PD redaction, Q&A concatenation | Correctly depends on `guard`, but accepts raw string-key dictionaries. |
| `steps.py` | Structured LLM call/repair, response normalization, vocabulary filtering, vote aggregation, legacy block/item calls | Imports the concrete `llm.client` module; combines an application port, protocol parsing, domain normalization, and retry-repair policy. |
| `schemas.py` | LLM DTOs, domain profile, legacy work plans, composer plan, stack, questions, final response | One cross-layer schema module; final result contains untyped pricing/proposal dictionaries. |
| `config.py` | Schemas and loaders for estimator, pricing, analogs, legacy catalog, stack, risks; cross-file checks | Estimator owns configuration models for three runtime packages and both old/new pipelines. |
| `profile_rules.py` | Defaults, assumptions, gates, type classification, hard nodes, complexity, KP mode, PD/load/accuracy/latency/interface/deployment, client-tech verdicts, legacy code-added blocks | Domain policy plus migration/legacy policy in one 550-line module; depends on stack policy. |
| `composer.py` | Unit skeleton, tag evaluation, channel/integration/policy units, caps, defaults, research fallback, accuracy policy | Domain composition plus normalization policy plus research decision. |
| `research_stub.py` | Intended `custom_unit` fallback | Its early return prevents the normal composer caller from adding the fallback. |
| `stack_rules.py` | Legacy item stack match, composer unit stack match, client-tech verdicts, generic condition interpreter | New path reuses a legacy catalog and synthesizes unconfigured choices. |
| `risks.py` | Builds risk signals, scores catalog hit ratio, constructs proposal DTOs | Estimator domain imports `proposal.kp_schema.KpRisk` directly. |
| `normalize_items.py` | Legacy item dedupe/rank/caps/drop policy | Deprecated-path business policy remains fully active and hard-coded. |
| `pipeline.py` | Composition root, input prep, LLM factory task names, both pipelines, analog path I/O, scoring adaptation, questions, risk selection, proposal fill/render, logging, error mapping, concurrency | Application orchestration owns infrastructure, business policy, path resolution, adapters, presentation assembly, and compatibility mode. |
| `pricing/*` | Deterministic legacy and units scoring, formatters, analog self-check, sensitivity | Generally cohesive, but `score_units` contains business-stage policy and extensive silent defaults. |
| `analogs/*` | Index file I/O, aggregate lookup, tag extraction | Clear package; malformed rows are skipped rather than surfaced. |

### Actual composer flow

1. `estimate()` selects policy/mode and calls `prepare_estimate_input` (`pipeline.py:69-102`).
2. It creates task `"estimate_profile"`, calls/repairs JSON, normalizes facts, and derives profile (`pipeline.py:104-118`; `steps.py:58-88,145-350`).
3. Gate may return a declined result (`pipeline.py:119-131`).
4. `compose(profile, extras=None, cfg=cfg)` is called; therefore the documented optional extras/modules step is never used (`pipeline.py:177`; `composer.py:13-103`).
5. Unit dictionaries cross into `pricing.score_units` and a raw estimate dictionary comes back (`pipeline.py:180-189`).
6. The pipeline resolves/loads the analog index path, builds tags, looks up aggregates, converts `UnitsEstimate` to legacy `Estimate`, and copies selected fields back into a dictionary (`pipeline.py:191-236`).
7. Stack choices are requested from the legacy stack catalog; unmatched units receive fabricated values (`pipeline.py:238-244`; `stack_rules.py:67-120`).
8. Questions are made from assumptions with `impact_pct=0.0`; no composer sensitivity/rescore occurs (`pipeline.py:246-254,316-341`).
9. Result is created, risks are selected, deterministic slots are generated, and proposal fill/render is attempted (`pipeline.py:256-291`).
10. Any proposal exception is swallowed into `kp_fill_failed`; the result remains `estimated` (`pipeline.py:290-293`).

### Actual legacy flow

The same entry point runs LLM blocks, creates hard-coded code items, concurrently runs LLM items using one shared task client, normalizes items, selects stack, scores via the legacy catalog, performs analog self-check and sensitivity questions, then returns without KpDocument fill (`pipeline.py:344-526`). This is not a thin compatibility adapter; it is a second product implementation embedded in the main orchestrator.

## Findings

### C-001 — Free/unmatched projects never receive the contractual research fallback

- Severity: **CRITICAL**
- Criterion: **RC-2 Data integrity, RC-5 Contracts**
- Evidence:
  - Every plan starts with common units (`composer.py:49-51`), and `free` adds at least `eval_set` (`config/estimator/types.yaml:94-100,218-220`).
  - `compose` detects an unmatched `free` plan and calls `apply_research_stub` (`composer.py:84-90`).
  - `apply_research_stub` immediately returns unchanged whenever any entry exists (`research_stub.py:8-15`).
  - The contract requires unmatched domains to produce `custom_unit` / manual review (`estimate_pipeline.md:22-27,36-38,71`; `scoring.md:22-25,82`).
  - Tests cover known skeletons and gates but no successful `free`/unmatched estimate (`test_composer.py:67-102,154-178`; `test_composer_pipeline.py:54-103`).
- Impact: unfamiliar projects receive generic common work only, without custom effort, complex pricing mode, or mandatory review. This can materially underprice precisely the least-known work.
- Recommendation: replace the implicit “plan non-empty” check with a typed composition outcome (`matched_domain_units`, `policy_units`, `needs_research`) and test free/unmatched projects end-to-end.

### C-002 — Composer stack output is fabricated rather than selected from a unit stack catalog

- Severity: **CRITICAL**
- Criterion: **RC-2 Data integrity, RC-4 Architecture, RC-5 Contracts**
- Evidence:
  - `match_stack_units` searches stack entries by exact `item_key == unit key` (`stack_rules.py:124-132`).
  - The shipped `stack_catalog.yaml` is explicitly “draft” and is keyed by legacy items such as `telegram_bot`, `extract_fields`, and `tiny`, while composer units are `channel_telegram`, `llm_extract`, `kb_retrieval`, etc. (`stack_catalog.yaml:1-6,82-89,170-177,290-307`; `units.yaml:110-118,319-327`).
  - On no match, code creates `stack_key="unit_<key>"`, title from the raw key, and assigns the first unrelated rationale in the catalog (`stack_rules.py:91-108`).
  - Config cross-checks validate fallback coverage only for the legacy catalog, not composer units (`config.py:458-472`).
  - Composer tests assert price/KP existence but never validate stack semantics (`test_composer_pipeline.py:78-103`).
- Impact: client КП can claim a “stack” that was never configured or reviewed, with an unrelated rationale. This violates the deterministic stack contract and can misrepresent the proposed architecture.
- Recommendation: define a composer-specific typed stack catalog keyed by globally unique unit/layer capabilities; require complete or explicitly optional coverage at config load; never synthesize client-facing technology choices.

### C-003 — Business policy remains split between YAML and hard-coded Python, with conflicting sources of truth

- Severity: **CRITICAL**
- Criterion: **RC-3 Hidden hardcoding, RC-4 Architecture**
- Evidence:
  - Profile policy hard-codes gate mappings, load ranking, latency ranking, fallback PD/accuracy sets, deployment outcomes, GPU task types, and legacy injected units (`profile_rules.py:211-236,284-286,347-350,356-366,389-392,398-405,420-436,466-503,514-546`).
  - Composer hard-codes load→volume mapping, accuracy-triggered `human_review_queue`, multilingual aliases, and policy semantic keys (`composer.py:84-103,127-134,185-204`).
  - Legacy normalization still hard-codes complete item families, caps, preferences, and interface behavior (`normalize_items.py:13-23,40-47,91-103,115-180,184-237,241-303`).
  - Pricing hard-codes five-day weeks, reserve pricing class, stage shares, stage IDs, and numerous fallback rates/thresholds despite validated config (`score_units.py:126-158,230-239,261-279`).
  - `types.yaml.gates` and `gpu_rule.needs_gpu_stack_keys` are loaded but not used by the corresponding rules (`types.yaml:3-17`; `profile.yaml:291-299`; `profile_rules.py:211-236,489-503`).
  - `normalize_policy.free_compose_cap` is loaded but unused (`config.py:120-129`; `normalize_policy.yaml:1-6`).
- Impact: changing tracked policy does not reliably change estimates; unused config creates false confidence; calibration cannot be explained from one source; old and new pipelines encode different business truth.
- Recommendation: establish typed policy objects per bounded context. Code should implement generic evaluators; business sets, mappings, caps, ranks, stage allocation, and fallback behavior should be validated policy/config or explicit typed constants when they are protocol invariants.

### C-004 — Configuration accepts structurally valid but semantically invalid policy and fails late

- Severity: **CRITICAL**
- Criterion: **RC-2 Data integrity, RC-3 Hidden hardcoding, RC-5 Contracts**
- Evidence:
  - `tag_rules`, `type_matrix`, `hard_node_rules`, `kp_mode_rules`, `hours`, `when`, and `risk_reserve` are raw dictionaries (`config.py:67-84,89-102,132-138,173-190,199-208,230-251`).
  - Cross-checking validates only selected unit references and legacy stack references (`config.py:350-411,413-493`).
  - No check ensures tag defaults/point keys belong to enums, rule conditions reference declared tags/values, type-matrix values exist, gate keys match prompt/runtime, hard-node IDs are unique, question priorities exist, risk signals are known, `rate_class_override` is valid, scalable units have valid scale data, anchors are ordered/positive, or all composer units have stack behavior.
  - The `profile_link` check is a no-op (`config.py:488-493`).
  - `catalog_by_key` still silently shadows duplicate legacy keys despite the known `email_send` collision (`config.py:276-290`; `catalog.yaml:637-650,689-701`).
- Impact: typoed or drifting YAML can silently remove work, choose defaults, fabricate stack rows, or change prices. Failures occur during a client estimate rather than at configuration load.
- Recommendation: split schemas by package and replace raw rule dictionaries with discriminated Pydantic models/value objects plus comprehensive cross-file referential checks. Remove `catalog_by_key` or key it losslessly.

### C-005 — The LLM input/output boundary is not safe or strict enough for an estimation policy engine

- Severity: **CRITICAL**
- Criterion: **RC-1 Security, RC-2 Data integrity, PD boundary**
- Evidence:
  - `question_key` is neither bounded, redacted, escaped, nor validated before direct insertion into the model message (`input_prep.py:51-64`). Only `answer_text` is protected.
  - User content is concatenated into XML-like delimiters without escaping delimiter tokens (`input_prep.py:51-64`; `steps.py:367,435,487`). The prompt asks the model to treat `<tz>` as data, but a user can close/reopen those textual delimiters.
  - Raw LLM wrappers are dictionaries with `extra="ignore"` (`schemas.py:224-273`); `gate_signal`, `channels`, `type_tags`, and `integration_kind` are not vocabulary-validated (`steps.py:229-265`).
  - `type_tags` accepts arbitrary nested values and directly controls composition/complexity (`schemas.py:57-59`; `composer.py:107-145`; `profile_rules.py:307-315`).
  - The prompt injects `profile.vocabularies`, but that config omits closed definitions for gate signals, type tags, channels, and integration kind (`steps.py:360-367`; `profile.yaml:93-311`).
- Impact: untrusted strings can cross the privacy boundary through a key, weaken prompt/data separation, and steer priced unit composition through unvalidated tags. This is not remote code execution, but it is a security and estimate-integrity boundary failure.
- Recommendation: model answers as a strict typed request with an enum/allow-listed question key; redact all user-controlled strings; serialize user data as one explicit JSON field; define strict nested LLM output DTOs and validate every policy-driving value against the active project type/config.

### I-006 — `pipeline.py` is a god orchestrator and reverses package boundaries

- Severity: **IMPORTANT**
- Criterion: **RC-4 Architecture, RC-7 Quality**
- Evidence:
  - The 560-line module owns composition, domain policy, task names, file path resolution, analog I/O, pricing adapters, stack/questions/risks, proposal rendering, logging, error mapping, concurrency, and two pipelines (`pipeline.py:69-560`).
  - Estimator directly imports pricing and analog infrastructure and lazily imports proposal presentation (`pipeline.py:13-43,273-274`).
  - Estimator risk selection constructs `proposal.KpRisk` (`risks.py:7-40`).
  - `EstimatorConfig` owns pricing and analog config models (`config.py:262-274,312-346`).
- Impact: changes in proposal, pricing representation, analog storage, or compatibility mode force estimator changes; domain logic cannot be tested independently from orchestration.
- Recommendation: use an application service with injected ports (`ProfileClassifier`, `AnalogProvider`, `Pricer`, `ProposalBuilder`) and domain-owned result types. Keep file/client adapters in composition/infrastructure modules.

### I-007 — The documented composer pipeline is only partially implemented and the manual overstates it

- Severity: **IMPORTANT**
- Criterion: **RC-5 Contracts, RC-7 Documentation**
- Evidence:
  - Composer always passes `extras=None`; `estimate_modules` is absent from runtime task config/calls (`pipeline.py:177`; `estimate_pipeline.md:20-25,55-63`).
  - `estimate_kp_slots.yaml` and prompt exist, but runtime uses `_kp_slots_deterministic` and never creates that task (`pipeline.py:278-288,299-313`).
  - Composer questions assign `impact_pct=0.0` and do not use pricing sensitivity (`pipeline.py:316-341`), while the scoring contract says questions are architecture-prioritized and impact remains computable (`scoring.md:66-69`).
  - The architecture manual states “questions (≤6)” and “KpDocument fill” without identifying these placeholder implementations (`manuals/architecture.md:80-99`).
  - `EstimateConfig()` defaults to legacy while product config defaults to composer, an explicitly tested split that complicates every direct caller (`test_composer_pipeline.py:136-143`).
- Impact: consumers and planners cannot tell implemented behavior from staged placeholders; unused task/config assets appear production-ready.
- Recommendation: publish an explicit capability/version object for Phase 1, remove unused runtime task configs until implemented, and make one default authoritative.

### I-008 — Data models are strict at some boundaries but stringly and lossy inside the domain

- Severity: **IMPORTANT**
- Criterion: **RC-2 Data integrity, RC-7 Quality**
- Evidence:
  - `ProfileDerived` uses unconstrained strings for all policy dimensions (`schemas.py:111-127`).
  - `EstimateResult.estimate`, `risks`, and `kp` are raw dictionaries (`schemas.py:199-218`).
  - Conditions and context rely on string keys such as `"task_types.primary"`, `"interface_final"`, and arbitrary `when` dictionaries (`stack_rules.py:165-210`; `config.py:173-190`).
  - Legacy `code_added_blocks` returns positional tuples, losing field meaning (`profile_rules.py:506-546`).
  - `EstimatorDeps` is mutable despite representing immutable dependencies (`pipeline.py:59-66`).
- Impact: refactors are not compiler/type-checker assisted; typos become silent non-matches; adapters repeatedly dump/reparse models.
- Recommendation: keep Pydantic for external/config/LLM boundaries. Introduce enums and frozen domain value objects for gate/type/tier/deployment/unit key/rule condition; use frozen dataclasses for internal execution context and scored/composition outcomes; replace positional tuples and final raw dicts with named models. Dataclasses are not required for wire DTOs already well served by Pydantic.

### I-009 — Error taxonomy collapses unrelated failures and permits partial success

- Severity: **IMPORTANT**
- Criterion: **RC-6 Error handling and logging**
- Evidence:
  - Provider outage, schema parse failure after repair, and unexpected legacy worker exceptions all become `StepError("provider_unavailable")` (`steps.py:58-88`; `pipeline.py:408-415`).
  - `estimate()` catches only `StepError`; config, scoring, analog, and composition defects escape without an estimator-level typed result (`pipeline.py:104-163`).
  - Proposal fill catches every `Exception`, logs only its class, sets a flag, and returns `status="estimated"` with no KP (`pipeline.py:278-293`).
  - Config loading catches every exception and suppresses the exception chain (`config.py:302-309`).
  - Malformed analog rows are skipped with only line number (`analogs/index.py:41-65`).
- Impact: operators cannot distinguish configuration defects, invalid model output, transient provider errors, domain invariant violations, and presentation failures. Clients may receive a nominally estimated response missing its required deliverable.
- Recommendation: define typed `ConfigurationError`, `ModelOutputError`, `ProviderUnavailable`, `DomainInvariantError`, `PricingError`, and `ProposalBuildError`; preserve causal chains; decide and test whether KP failure fails the operation or returns an explicit partial status.

### I-010 — Risk scoring is an undocumented hit-ratio heuristic with false-negative behavior

- Severity: **IMPORTANT**
- Criterion: **RC-2 Data integrity, RC-5 Contracts**
- Evidence:
  - Risk probability is computed as matched signals divided by the number of configured aliases (`risks.py:20-30`).
  - Adding synonyms to `signals` therefore lowers the score for the same evidence.
  - A single explicit healthcare signal scores only 1/6 (or 2/6 after synthetic `pd_sensitive`) against threshold 0.55 and suppresses `medicine_pd` (`risks.yaml:4-12`; `risks.py:46-70`).
  - The test has to add unrelated `medicine` and `biometrics` signals to make a healthcare risk appear and documents this workaround (`test_risks.py:18-44`).
  - `default_threshold` is effectively dead because `min_score` is never `None` (`config.py:132-145`; `risks.py:28-30`).
- Impact: probable sensitive-data risks can be omitted from client КП; catalog maintenance changes probability unintentionally.
- Recommendation: define explicit any/all/weighted evidence rules per risk or consume a separately validated score. Test each single strong signal and synonym invariance.

### I-011 — Legacy compatibility is a second architecture, not an isolated adapter

- Severity: **IMPORTANT**
- Criterion: **RC-4 Architecture, RC-7 Quality**
- Evidence:
  - Legacy code occupies roughly half of `pipeline.py`, all of `normalize_items.py`, legacy functions in `profile_rules.py`/`stack_rules.py`, legacy config models, and `catalog.yaml` (`pipeline.py:344-526`; `normalize_items.py:1-322`; `config.py:194-252`).
  - It has separate work decomposition, policy, scoring, questions, output shape, and concurrency behavior.
  - It does not fill KpDocument, unlike composer (`pipeline.py:510-526`).
- Impact: every schema/config change must preserve two inconsistent products; dead compatibility policy obscures the new architecture and is a continuing source of hardcoding.
- Recommendation: freeze legacy behind a small top-level adapter and removal deadline, then delete it after snapshot/parity tests. Do not carry legacy models into the target domain package.

### I-012 — Concurrency semantics are hidden and unsafe for a stateful task client

- Severity: **IMPORTANT**
- Criterion: **RC-4 Architecture, RC-6 Error handling**
- Evidence:
  - One `items_client` instance is created and shared by all worker threads (`pipeline.py:391-407`).
  - The task-client protocol does not guarantee thread safety (`llm/client.py:44-55`).
  - Results and metadata are appended in completion order (`pipeline.py:407-419`), making output ordering nondeterministic.
  - `max_parallel_items` controls workers but there is no per-provider concurrency policy, cancellation policy, or deterministic collection.
  - The delay test checks only success/count, not byte-stable output (`test_estimate_pipeline.py:190-200`).
- Impact: a future stateful adapter can race; partial calls continue after one failure; repeated runs can differ in metadata/stack order.
- Recommendation: create one client/call context per task invocation or require a documented thread-safe port; collect by source index; cancel pending work on terminal failure; make concurrency an injected execution policy.

### I-013 — Test architecture validates happy shapes but misses semantic invariants

- Severity: **IMPORTANT**
- Criterion: **RC-7 Quality, weak-test aspect of RC-8**
- Evidence:
  - Composer tests verify unit subset, nonzero price, and KP presence but not exact policy provenance, stack validity, or proposal completeness (`test_composer.py:67-102`; `test_composer_pipeline.py:54-120`).
  - No test covers successful `free`, `custom_unit`, unused `free_compose_cap`, unknown tag keys/values, malformed cross-file rules, question-key privacy/injection, KP fill failure semantics, or config completeness for composer stack.
  - Risk tests encode the flawed alias hit-ratio rather than a domain expectation (`test_risks.py:18-44`).
  - Legacy integration assertions are coupled to internal block/item dictionary layout (`test_estimate_pipeline.py:48-147`) and do not protect the composer architecture.
  - Live smoke performs one scenario and only broad positivity/schema checks (`test_estimate_smoke.py:23-71`).
- Impact: 87 passing tests provide regression confidence for existing implementation details but not for core contract correctness.
- Recommendation: add domain invariant tables, config contract tests, golden composition/stack/price outputs, metamorphic tests (ordering/synonyms/config edits), and failure-boundary tests.

### N-014 — Normalization code duplicates concepts and contains misleading/dead branches

- Severity: **NICE-TO-HAVE**
- Criterion: **RC-8 Readability/dead code**
- Evidence: `normalize_items.py` defines `_VOICE_INPUT` including `voice_sip` but later filters it with `startswith("stt_")` (`normalize_items.py:22-23,306-321`); comments contradict behavior around knowledge selection (`normalize_items.py:197-203`); a `simple_web` branch contains a no-op `pass` (`normalize_items.py:220-228`).
- Recommendation: delete with legacy or rewrite as declarative policy tests; do not mechanically clean it while both pipelines remain.

### N-015 — Public API documentation does not consistently follow the Russian-docstring rule

- Severity: **NICE-TO-HAVE**
- Criterion: **RC-7 Quality/config/docs**
- Evidence: public APIs throughout estimator/pricing use English docstrings (`pipeline.py:76-77`; `composer.py:19`; `profile_rules.py:26`; `config.py:313`; `score_units.py:125`), while the workspace requires Russian public docstrings.
- Recommendation: document only the retained public surface after boundary refactoring; do not spend effort documenting code scheduled for deletion.

### N-016 — Vote behavior is encoded as a boolean switch rather than the supplied count

- Severity: **NICE-TO-HAVE**
- Criterion: **RC-8 Readability**
- Evidence: any `votes > 1` executes exactly three calls (`steps.py:376-389`), while the function signature accepts an arbitrary integer. Current app validation limits values to 1 or 3, but the lower-level API does not express that invariant.
- Recommendation: use `Literal[1,3]`/enum at the boundary or iterate the explicit validated count.

### N-017 — Observability is safe but incomplete for architecture diagnosis

- Severity: **NICE-TO-HAVE**
- Criterion: **RC-6 Error handling/logging**
- Evidence: logs correctly avoid raw TZ/answers and report LLM metadata (`pipeline.py:529-560`), but composer/domain/scoring/analog/proposal stages have no individual timings, config version/fingerprint, deterministic execution ID, or typed failure stage. Normalization logs include note strings but only on legacy (`pipeline.py:420-433`).
- Recommendation: emit metadata-only stage completion/failure events with duration, counts, config/schema versions, task/prompt/model, and deterministic policy identifiers. Never log raw TZ, answers, evidence, contacts, IP/IP hashes, secrets, or unredacted model content.

## Complete hardcoding and magic-value inventory

Classification: **config** = move to validated tracked policy; **argument** = inject execution/runtime choice; **typed constant** = stable protocol/domain vocabulary but should be named/typed; **legitimate** = serialization/protocol mechanics; **remove** = legacy/dead behavior.

### `pipeline.py`

- `_INPUT_FLAG` error mapping — **typed constant**.
- Task names `"estimate_profile"`, `"estimate_blocks"`, `"estimate_items"` — **typed task-name constant/config reference**.
- Mode fallback `"composer"` and policy strings — **typed constant**; one authoritative default is required.
- Decline fallback `"other"` and `"provider_unavailable"` — **typed error taxonomy**, not arbitrary strings.
- Analog result field-copy list and `"analog_price_adjusted"` behavior — **typed adapter/policy**.
- `channels[:3]`, `assumptions[:4]`, generated IO/proposal Russian copy — **config/template policy**.
- `impact_pct=0.0`, `direction="either"`, `kind="profile"` — **placeholder that must be replaced**, not legitimate policy.
- Legacy `eval_dataset` volume `[100,100]` — **config**.
- Thread pool behavior and `max_workers` — worker count is already an **argument**; client lifetime, ordering, cancellation are missing execution-policy arguments.
- `norm_notes[:12]` log cap — **legitimate observability constant**, name it.
- Lazy proposal imports to avoid a cycle — **architecture smell**, not policy.

### `steps.py`

- Repair message and one repair — **typed protocol/execution policy** (shared structured-call utility).
- Fence regex and JSON-object requirement — **legitimate protocol constants**.
- Evidence cap `200`, purpose cap `150`, volume “first two” behavior — caps belong in **schema/config**; pair arity is **protocol**.
- Confidence/kind/volume-source literal sets — **enums/typed constants**.
- Scalar/list coercions and unknown-value dropping — **normalization policy**, explicitly version it.
- `votes <= 1` / hard-coded `range(3)` — **argument/invariant**.
- Majority exclusions for `task_types`, `client_language`, `client_tech` — **domain merge policy**.
- Prompt variable names and XML tags — **typed prompt contract**.

### `schemas.py`

- Default gate/type/tier/deployment/interface/KP mode, output format, pipeline, policy — **config/domain defaults**, not wire-schema defaults unless versioned.
- Max lengths 150/200 — **shared protocol constants** or config schema constraints.
- String literal unions already represent appropriate **typed protocol constants**.
- `extra="ignore"` on raw LLM wrappers — **unsafe tolerance policy**; prefer strict nested DTOs and explicit compatibility adapters.

### `config.py`

- Defaults for every threshold/cap/rate/path (`100`, `10000`, `0.10`, `40`, `2`, `8`, `2`, `3`, `0.55`, `4`, `8`, `0.5`, `15`) — production policy should be **required config** or a single versioned default profile, not duplicated fallback values.
- Default language list and rate-class strings — **config plus enums**.
- File names/relative config layout — **legitimate application protocol constants** in a package-specific loader.
- `"org_"` prefix semantics — **typed rate-class model**, not string convention.
- `missing[:5]` diagnostic cap — **legitimate observability constant**.
- Silent last-wins `catalog_by_key` — **remove**.

### `composer.py`

- `"free"`, source labels, scalable/fixed labels — **enums/typed constants**.
- Accuracy set `{"high","critical"}` and `human_review_queue` — **config**.
- Meaningful-free exclusion of only `eval_set` — **config/domain policy**, currently incomplete because common units also exist.
- Load→volume mapping — **config**.
- `"in"` condition operator — **typed rule DSL constant**.
- PD/multilingual semantic keys and aliases `("multi","multilingual")` — **config/enums**.
- Channel/integration caps correctly come from config; lowercasing behavior is a **normalization policy** that should be explicit.

### `profile_rules.py`

- Gate-signal→decline mappings — already duplicated by `types.yaml`; use **config**.
- AI scope sets, allowed decline reasons, `"none"` language exception — **enums/policy**.
- Type fallback `"free"` — **typed domain default**.
- Load→volume and rank maps — **config/typed ordering**.
- Complexity extras for integration count and undocumented/legacy — **config**.
- KP mode fallback threshold `3` and sensitive-PD rule — **config**.
- Fallback sensitive/high/critical signal sets — **remove fallback; require validated config**.
- Latency priority ordering and FPS `>0` rule — **config/domain policy**.
- Deployment decision tree and outputs — **config/rule table**.
- GPU task-type set and load order — **config**; currently ignores configured `needs_gpu_stack_keys`.
- Entire `code_added_blocks` key lists/purposes/conditions — **remove with legacy** or config-drive.

### `risks.py`

- Hit-count ratio, `max(1, len(signals))`, first-N ordering, synthetic signal names — **config/domain scoring policy**.
- Deployment/latency/integration-derived aliases — **typed signal mapping config**.
- Max risk count is correctly **config-driven**.

### `stack_rules.py`

- Maximum two options — contract-driven **typed/config constant**.
- First-match and exact-before-wildcard — **versioned rule semantics**.
- Fallback layer `"Logic"`, rationale first-entry/`"fastapi_default"`, synthetic `unit_` keys, underscore title conversion — **remove**; these invent client content.
- Context key strings and substring tech matching — **typed condition DSL/config normalization policy**.
- Default unrecognized client tech verdict `"accept"` — **business policy**, should be config/explicit decision.

### `research_stub.py`

- Size mapping and default `"M"`; `custom_unit`, `manual_review`, `research_stub` keys — **typed config/domain constants**. The custom size hours themselves correctly live in `units.yaml`.

### `input_prep.py`

- Delimiters `<answers>`, list marker, unknown key `"?"` — **typed serialization protocol** requiring escaping/strict keys.
- Error codes — **typed constants**.
- Limits correctly arrive as **arguments**.

### `normalize_items.py`

- All item families, ranks, preference lists, caps 1/2/3, interface sets, voice heuristics, and note key strings — **remove with legacy** or move wholesale to validated legacy policy config. None are legitimate protocol constants.

### `__init__.py`

- Export list — **legitimate package API constant**.

### Adjacent pricing/analogs used by estimator

- `score_units.py`: fallback rate table, org map, rounding, shares, reserve config, 5-day week, reserve priced as R3, fixes/tests as R2, and stage shares 45/25/30 — **config/domain policy**; pair summing/rounding helpers are **legitimate algorithms**.
- `unit_hours.py`: default exponent/step/custom sizes and `1e-9` — exponent/step/sizes are **config/arguments**; epsilon is a named **numeric algorithm constant**.
- `score.py`, `formulas.py`, `adds.py`, `sensitivity.py`: legacy formula constants/field names — **remove with legacy**; formula mechanics remain legitimate.
- `analogs.lookup.py`: default top-K/confidence thresholds duplicate config — require **config**; Jaccard and deterministic tie-break are **legitimate algorithms**.
- `analogs.index.py`: missing-file fallback and row-skip policy — **application policy** that should be explicit.

## Layer-mixing and dependency inventory

1. **Application → infrastructure directly:** `pipeline` loads analog files and knows repository/config paths.
2. **Application → presentation directly:** `pipeline` fills/renders KP; estimator risks return proposal DTOs.
3. **Domain → configuration aggregate:** profile/composer functions receive an all-packages `EstimatorConfig` rather than narrow policy interfaces.
4. **Domain → stack concern:** profile derivation calls `client_tech_verdicts` from stack rules.
5. **Transport types leak inward:** estimator steps import `ChatModel`, `LlmResponse`, and `LlmUnavailable` from concrete `llm.client`.
6. **Cross-package config ownership:** estimator config defines pricing/analog schemas and loads their files.
7. **Orchestration owns policy:** question construction, analog adjustment merge, path fallback, and output flags live in `pipeline`.
8. **Compatibility crosses every layer:** legacy DTOs/config/scoring/normalization/concurrency share the same package and entry point as composer.
9. **Presentation model leaks into domain:** `risks.select_risks` constructs `KpRisk`.
10. **Raw dictionary adapters erase boundaries:** repeated `model_dump()` calls move data across pricing/analog/proposal APIs without typed contracts.

Target dependency direction:

`estimator.domain <- estimator.application <- estimator.adapters`

`pricing.domain` and `analogs.domain` expose typed ports/results; the application composition root depends on their interfaces. `proposal` maps from an application result outside estimator domain. Configuration adapters build immutable domain policies at startup.

## Data-modeling assessment

### Keep Pydantic

- LLM response DTOs, but make nested objects strict and complete.
- Tracked YAML config schemas, split by owner package.
- External `EstimateResult`, `Profile`, and `KpDocument` wire contracts.
- Request answers and public API inputs.

### Good current dataclass uses

- `PreparedEstimateInput` is an appropriate small immutable internal value object.
- `ScoredUnit`, `UnitsEstimate`, legacy scored values, `AnalogRow`, and `AnalogLookupResult` are appropriate internal dataclasses, though collections should be immutable where practical.

### Concrete dataclass/value-object opportunities

- Freeze `EstimatorDeps` or replace it with a composed application service.
- Add `CompositionOutcome(entries, matched_rules, flags, needs_research)` rather than infer state from list contents.
- Add `EstimateInput(tz, answers)` and `ClarificationAnswer(key enum, redacted_text)` instead of dictionaries.
- Add typed `RuleCondition`, `TagRule`, `HardNodeRule`, `StackRule`, and `RiskRule`.
- Add `UnitKey`, `ProjectType`, `ComplexityTier`, `Deployment`, `RateClass`, and `PipelineMode` enums/value objects.
- Add a domain `SelectedRisk`; map it to `KpRisk` in proposal.
- Replace `(kind, purpose, keys)` tuples with a named legacy type until deletion.

Dataclasses are not inherently “cleaner” than Pydantic. The issue is not insufficient dataclass usage; it is weak boundary ownership and raw/stringly data after validation.

## Security/privacy assessment

- Positive: TZ and `answer_text` are redacted before LLM use; caps are applied before joining; logs observed in estimator tests contain metadata only (`input_prep.py:39-64`; `test_input_prep.py:30-140`).
- Critical gap: user-controlled `question_key` bypasses redaction/limits and textual delimiters are not escaped (C-005).
- Prompt injection: `estimate_profile_v2.md` explicitly says TZ text is data, which is useful, but textual tags are not a security boundary. Strict JSON transport and output allow-listing are required.
- Evidence fields remain redacted because the model sees redacted input, but they should never be logged or persisted beyond approved result/session scope.
- Analog path is config-controlled and resolved under a supplied root, but absolute paths are accepted (`pipeline.py:193-198,456-461`). For production, constrain it to the approved data root or inject an index provider.
- Phase-2 research persistence is not implemented here. Any future `data/estimator/rule_drafts` write must contain abstract/redacted rule material only, enforce retention/permissions, and never persist raw TZ/answers.

## Test and contract drift summary

- EST-001 from CR-001 is substantially fixed for `answer_text`; PRICE-001 is fixed for new unit keys but remains unresolved in the retained legacy catalog; EST-002 is only partially fixed because many policies remain hard-coded; EST-003 remains unresolved.
- `project_profile.md` names fields such as `extra_modalities`, IO hints, and full type-specific tag enums, but runtime schemas/prompts/config do not align completely (`project_profile.md:20-40`; `schemas.py:46-97,224-261`).
- `estimate_pipeline.md` describes optional modules/KP slot tasks; runtime does not call them.
- `scoring.md` requires `custom_unit` on empty/unmatched composition; runtime fails to add it.
- `kp_document.md` permits deterministic fill and capped LLM slots, but current deterministic slots are generic placeholders and proposal failure semantics are not explicit in the external result.
- `manuals/architecture.md` accurately states the broad flow but overstates stack/questions/KP completeness and does not describe the fabricated stack fallback or placeholder impact values.

## Proposed target package tree

No new top-level package is required. This is a proposed internal tree for planner approval:

```text
src/estimator/
  __init__.py                 # stable public application API only
  domain/
    enums.py                  # project/type/tier/deployment/rate identifiers
    profile.py                # facts-derived domain models and invariants
    composition.py            # UnitPlan, CompositionOutcome, generic rule evaluation
    stack.py                  # typed stack plan/rules
    risks.py                  # SelectedRisk and explicit evidence rules
    errors.py                 # domain error taxonomy
  application/
    service.py                # one composer use case; no file I/O or rendering
    ports.py                  # classifier, pricer, analog provider interfaces
    policies.py               # clarification/research execution decisions
  adapters/
    llm_profile.py            # strict structured task adapter
    analogs.py                # adapter to analogs package
    pricing.py                # adapter to pricing package
    config_loader.py          # assembles narrow immutable policies
  contracts/
    requests.py               # strict Pydantic request/answer DTOs
    responses.py              # external EstimateResult DTO and mappers
  legacy/
    pipeline.py               # temporary isolated old implementation
```

`proposal` remains outside estimator and consumes a typed completed estimate. Package direction is inward; domain never imports `llm`, `proposal`, file loaders, or settings.

## Migration plan (independently testable phases)

### Phase 0 — Freeze behavior and define acceptance

- Add semantic golden fixtures for known types, free/unmatched, sensitive PD, stack rows, risks, price/term, and failure states.
- Add config-validation tests and a no-raw-question-key privacy test.
- Retain unchanged: existing PD vectors, canned transport pattern, unit-hour tests, formatters.

### Phase 1 — Fix correctness boundaries before structural movement

- Fix research fallback and composer stack integrity.
- Make request answers strict and serialize user data safely.
- Introduce typed error/status outcomes for model/config/domain/pricing/proposal failures.
- Adapt, do not retain unchanged: profile prompt/schema and stack config.

### Phase 2 — Build typed domain policy beside current code

- Add enums/value objects and strict rule schemas.
- Parse existing useful YAML into narrow immutable policy objects.
- Implement pure profile derivation, composition, stack, and risk selection against those objects.
- Retain data after validation: most `types.yaml`, `units.yaml`, `rates.yaml`, `normalize_policy.yaml`, `risks.yaml`.
- Discard/replace: raw rule dictionaries and fabricated stack fallback.

### Phase 3 — Replace composer orchestration

- Add one application service with injected classifier/pricer/analog ports.
- Return a typed completed estimate; move proposal build/render to the caller/composition root.
- Preserve the external `estimate()` facade temporarily through an adapter.
- Retain unchanged where tests prove it: `prepare_estimate_input` core redaction behavior, analog aggregate algorithm, unit-hour curves, formatters.

### Phase 4 — Reconcile prompts and optional LLM tasks

- Version a strict profile prompt matching exact DTO/config vocabularies.
- Decide whether modules/extras and KP slots ship in Phase 1; delete dormant YAML/prompts if not.
- Add injection/adversarial and schema-repair tests.
- Adapt `estimate_profile_v2.md`; do not automatically retain `estimate_kp_slots_v1.md`.

### Phase 5 — Isolate and remove legacy

- Move old path behind a temporary `legacy` adapter with snapshot tests.
- Remove `normalize_items.py`, block/item steps, legacy catalog/rates fields, and old prompts after owner-approved parity/rollback criteria.
- Discard: `estimate_blocks*`, `estimate_items*`, `blocks.yaml`, `catalog.yaml`, legacy stack rows, `code_added_blocks`.

### Phase 6 — Documentation and operational telemetry

- Update contracts/manual to implemented capabilities only.
- Add metadata-only stage timings/config versions and failure-stage codes.
- Run offline gates, live profile/estimate smoke, and owner walkthrough on the golden cases.

## Atomic remediation backlog

### P0 — Correctness/security

1. **EST2-001 (`input_prep`)**: replace answer dictionaries with strict request DTO; enum/allow-list and cap `question_key`; redact every user-controlled string; JSON-serialize the redacted payload.
2. **EST2-002 (`composer`/`research_stub`)**: add explicit `needs_research`; guarantee `custom_unit` for unmatched/free; add free-type integration test.
3. **EST2-003 (`stack_rules`/config)**: prohibit synthetic stack fallback; add composer unit stack schema and full referential validation.
4. **EST2-004 (`config`)**: type all rule dictionaries and fail on invalid conditions, enums, references, duplicate IDs, anchors, and unused policy keys.
5. **EST2-005 (`steps`)**: strict nested Profile LLM DTO; validate all policy-driving fields/tags/channels/gates.

### P1 — Architecture

6. **EST2-006 (`domain`)**: introduce typed enums/value objects and `CompositionOutcome`.
7. **EST2-007 (`application`)**: extract composer use case from `pipeline.py`; inject profile, pricing, analog ports.
8. **EST2-008 (`proposal` boundary)**: return domain selected risks and typed estimate; move KP mapping/render outside estimator.
9. **EST2-009 (`config ownership`)**: move pricing and analog config schemas/loaders to their packages; estimator loader composes narrow configs.
10. **EST2-010 (`errors`)**: add typed error taxonomy and explicit partial/failure response semantics.
11. **EST2-011 (`legacy`)**: isolate legacy path and publish removal criteria/date.

### P1 — Policy/config

12. **EST2-012 (`profile policy`)**: make gates, deployment, GPU, ranking, and complexity rules config-driven; remove unused duplicate config.
13. **EST2-013 (`composer policy`)**: externalize accuracy review unit, load mapping, multilingual aliases, and free matching criteria.
14. **PRICE2-001 (`score_units`)**: validate required rates; move five-day calendar, reserve pricing, and stage shares into explicit policy.
15. **RISK2-001 (`risks`)**: replace alias-count ratio with explicit any/all/weighted evidence rules; test single strong signals.
16. **STACK2-001 (`stack config`)**: replace draft legacy catalog for composer; use reviewed titles/rationales only.

### P2 — LLM/prompts and execution

17. **LLM2-001 (`estimate_profile`)**: align prompt, DTO, config vocabularies, and version; include all required fields or remove them from contract.
18. **LLM2-002 (`optional tasks`)**: either implement typed `estimate_modules`/`estimate_kp_slots` adapters or remove dormant configs/prompts.
19. **EST2-014 (`execution`)**: client-per-call or thread-safe port contract; deterministic indexed collection and cancellation.
20. **EST2-015 (`questions`)**: typed architecture questions with meaningful impact/provenance for composer; remove zero-impact placeholder.

### P2 — Tests/docs/observability

21. **TEST2-001**: golden composer outputs for every type plus free/unmatched.
22. **TEST2-002**: config mutation/rejection matrix and composer stack completeness.
23. **TEST2-003**: adversarial delimiter/question-key/privacy and strict output tests.
24. **TEST2-004**: risk synonym invariance and single-signal cases.
25. **TEST2-005**: deterministic concurrency and failure cancellation.
26. **DOC2-001**: update contracts/manual after implemented capability decisions.
27. **OBS2-001**: metadata-only stage timings, config/schema version, and typed failure stage; no raw TZ/answers/evidence/PD/IP/secrets.

## Positive observations

- Server-side TZ/answer-text redaction and caps are present and tested.
- Unit keys in the new catalog are globally unique and unit pricing is deterministic.
- Pricing dataclasses and pure hour curves are substantially reusable.
- Pydantic config models are frozen and generally forbid unknown top-level keys.
- Analog runtime output remains aggregate-only.
- Logs reviewed in the estimator path avoid raw user text and contacts.
- The composer concept—typed profile → deterministic units → deterministic pricing—is the correct foundation; the failure is incomplete boundary/policy implementation, not the core product direction.
