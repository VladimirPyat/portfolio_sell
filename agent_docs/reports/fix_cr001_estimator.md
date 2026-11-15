# Fix tickets CR-001 — estimator / pricing

Source: `agent_docs/reports/code_review_001.md`  
Owner: @BugFixer · Review-ID: **CR-001** · Verdict: FAIL  
Module scope: `src/estimator/`, `src/pricing/`, related `config/`, estimator tests, `manuals/architecture.md` (normalization docs only)  
Commit policy: **one commit for this file's tickets** (or one commit per Critical ticket if the owner prefers smaller diffs). Do not touch `src/llm/`, `src/api/`, or landing.

## Findings to fix (this module)

### C-001 — Clarification answers bypass mandatory server-side redaction

- Severity: **CRITICAL** · Criterion: RC-1 Security, PD boundary item 2
- Evidence: `src/estimator/pipeline.py:70-97` redacts `tz_text`, then appends every raw `answer_text` to the LLM input. Integration tests cover only the initial ТЗ path.
- Impact: phone/email/handle/numeric ID in clarification answers can reach the LLM unredacted.

### C-002 — Catalog identity is lossy and already collides

- Severity: **CRITICAL** · Criterion: RC-2 Data integrity, RC-4 Architecture
- Evidence: duplicate `email_send` in `config/pricing/catalog.yaml` (integrations + output_channel); validation allows duplicate keys across blocks; `catalog_by_key` keeps the last duplicate; pipeline/scorer look up by key alone.
- Impact: wrong hours/reasons/stack/sensitivity for colliding keys; silent breakage on future catalog edits.

### C-003 — Undocumented hard-coded policy overrides config-driven estimation

- Severity: **CRITICAL** · Criterion: RC-3 Hidden hardcoding, RC-4 Architecture
- Evidence: channel caps/ranks, knowledge-size selection, UI/output/integration caps, deployment/GPU task types, and code-added priced item keys live in `normalize_items.py` / `profile_rules.py` / orchestration.
- Impact: tracked config changes do not fully control estimate behavior; architecture manual omits the post-LLM normalization pricing effect.

### N-011 — Parallel estimator metadata and stack ordering are nondeterministic

- Severity: **NICE-TO-HAVE**
- Evidence: item futures append in completion order; stack choices preserve that order.

## Tickets

### Critical

**EST-001 — Redact and bound clarification answers**

- Scope: `src/estimator/pipeline.py`, estimator input helpers, integration tests.
- Acceptance criteria:
  - Every clarification answer passes server-side PD redaction before any LLM call or persistence.
  - Answer count/length and delimiter handling are explicit and validated.
  - Shared PD vectors prove raw fragments never reach canned LLM messages or logs.
- Dependencies: none.
- Suggested commit subject: `fix(estimator): redact clarification answers before LLM`

**PRICE-001 — Make catalog item identity lossless**

- Scope: estimator config model, pipeline, pricing scorer, stack/sensitivity helpers, real-catalog tests.
- Acceptance criteria:
  - Resolution uses `(block_kind, key)` everywhere, or keys are globally unique and validated.
  - Existing `email_send` entries cannot shadow one another.
  - Cross-checks reject ambiguous references; tests verify correct hours/reasons per block.
- Dependencies: none; complete before recalibration.
- Suggested commit subject: `fix(pricing): make catalog item identity lossless`

**EST-002 — Externalize estimator normalization policy**

- Scope: normalization/profile policy, tracked estimator config, architecture manual, tests.
- Acceptance criteria:
  - Caps, rankings, mappings, GPU task sets, and code-added item keys are validated config.
  - Pure code evaluates an injected immutable policy.
  - The implemented architecture documents normalization and its pricing effect.
- Dependencies: PRICE-001 (policy references need unambiguous item identities).
- Suggested commit subject: `refactor(estimator): externalize normalization policy to config`

### Nice-to-have

**EST-003 — Stabilize parallel output order**

- Scope: item-future collection, metadata/stack ordering, deterministic tests.
- Acceptance criteria: varied worker completion timing yields identical normalized result ordering.
- Dependencies: EST-002 recommended.
- Suggested commit subject: `fix(estimator): stabilize parallel item ordering`

## Implementation order (this commit set)

1. EST-001 (privacy boundary — do first)
2. PRICE-001
3. EST-002
4. EST-003 (optional in the same commit if small)

## Out of scope

- LLM port split / error taxonomy (`fix_cr001_llm.md`)
- API proxy/IP logging (`fix_cr001_api.md`)
- Widget/landing SSOT generation

## Constraints

- Never log raw user/ТЗ/answer text, contacts, IP/IP hashes, or secrets.
- Do not weaken PD/redaction tests.
- Do not read `.env` or print secrets.
- Prefer existing guard redaction helpers; reuse shared `tests/fixtures/pd_vectors.json`.
- Run `scripts/dev/check.sh` (or at least estimator/pricing unit + integration tests) before handing off.
