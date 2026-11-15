# Code Review CR-001

## Scope and verdict

- Scope: implemented production surface in `src/`, `deploy/sweb/`, and `ai_landing/`; relevant tracked configuration, contracts, tests, and `manuals/architecture.md`.
- Focus: clean code, clean architecture, LLM/config/secret flow, privacy and security boundaries, error semantics, logging, and material documentation drift.
- Verification: `scripts/dev/test.sh` completed successfully (exit code 0). Passing tests do not cover the critical gaps below.
- Verdict: **FAIL**
- Counts: **CRITICAL 3 · IMPORTANT 6 · NICE-TO-HAVE 3**

The verdict follows `review-process.mdc`: any CRITICAL finding requires FAIL. Linter-owned issues are excluded from these counts.

## Representative flows traced

### Backend settings → LLM → chat API

1. `Settings` optionally selects the repository-root `.env`, then Pydantic Settings reads `APP_ENV` and explicitly aliased provider keys (`src/core/settings.py:23-31, 199-226`).
2. The `Settings` post-validator selects `dev` or `prod` from `config/app.yaml` (`src/core/settings.py:229-236`; `config/app.yaml:8-89`).
3. A task YAML selects provider, model, prompt, retries, timeout, and response shape. `providers.yaml` supplies `base_url` and the provider key's env-variable name (`src/llm/registry.py:43-77`; `config/llm/providers.yaml:1-15`).
4. `create_task_client` resolves that env-variable name through a hard-coded whitelist in `Settings.api_key_for_env`, reads the prompt, and creates the OpenAI-compatible client (`src/core/settings.py:276-292`; `src/llm/client.py:192-218`).
5. The application actually injects `LazyTaskClient` instances. Configuration/key failures are therefore warnings at startup and become `LlmUnavailable` on the first request (`src/api/main.py:56-67`; `src/llm/client.py:222-249`).
6. `Assistant` performs classification and grounded answering, then `api.chat` maps `LlmUnavailable` to `503 provider_unavailable` and every other exception to `500 internal` (`src/assistant/pipeline.py:161-190, 212-278`; `src/api/chat.py:76-111`).

### Browser chat → EU backend

The widget redacts before sending, stores only the redacted message in session storage, and renders model output as text plus narrowly parsed Markdown links (`ai_landing/js/widget.js:61-125, 229-253, 338-425`). The API checks size before counting, resolves an IP bucket, rate-limits, redacts again, and passes only redacted text to the assistant (`src/api/chat.py:76-98`). Sessions are in memory and KB misses are the sole persisted redacted user text (`src/assistant/sessions.py:29-107`; `src/assistant/misses.py:73-149`).

### Lead form → RU handler

The same-origin form posts URL-encoded fields to `/lead` (`ai_landing/lead.html:38-99`; `ai_landing/js/lead_form.js:140-176`). The RU handler loads its separate env/config, validates origin, timing, consent and fields, rate-limits by a daily salted hash, sends SMTP mail, and spools on failure (`deploy/sweb/lead_handler/app.py:128-206`). No form values are sent to the EU backend; only a miss/session marker is sent after success (`ai_landing/js/lead_form.js:104-122`).

## Secret and APP_ENV flow summary

No embedded provider or SMTP password was found. Tracked `.env.example` files contain names/placeholders only, and reviewed logs use task names, key names, status classes, and counts rather than values.

The backend flow is:

`process environment (wins) / optional root .env → Settings aliases → APP_ENV → config/app.yaml profile → task YAML provider → providers.yaml api_key_env → Settings.api_key_for_env whitelist → LlmClient`.

The RU lead flow is separate:

`process environment (wins) / LEAD_ENV_FILE or deploy app-dir .env → APP_ENV → lead_config.json profile + optional LEAD_* overrides → required SMTP key check → SmtpSender`.

This is mostly safe, but not easy to understand because two unrelated loaders implement different behavior, missing backend keys fail only on first use, and neither loader enforces the documented private file mode. Findings I-004 through I-006 address this.

## Findings

### C-001 — Clarification answers bypass mandatory server-side redaction

- Severity: **CRITICAL**
- Criterion: **RC-1 Security**, PD boundary item 2; `guard.md` mandatory server redaction.
- Evidence: `src/estimator/pipeline.py:70-97` redacts `tz_text`, then appends every raw `answer_text` directly to the LLM input. `tests/integration/test_estimate_pipeline.py:202-213` verifies only the initial ТЗ path and supplies no clarification answers.
- Impact: a clarification answer containing a phone, email, handle, numeric ID, or other sensitive text can reach the LLM provider unredacted. This breaks the end-to-end privacy boundary even though the initial ТЗ is protected.
- Fix guidance: validate and redact each answer independently before combining it with the ТЗ; cap answer size/count; neutralize delimiters; add a test that sends every shared PD vector through `answers`.

### C-002 — Catalog identity is lossy and already collides

- Severity: **CRITICAL**
- Criterion: **RC-2 Data integrity**, **RC-4 Architecture**, `scoring.md` item identity contract.
- Evidence:
  - `config/pricing/catalog.yaml:637-648` defines `email_send` for `integrations`.
  - `config/pricing/catalog.yaml:689-700` defines the same key for `output_channel`.
  - Validation permits duplicate keys across blocks because it checks only `(block_kind, key)` (`src/estimator/config.py:120-126`).
  - `catalog_by_key` silently keeps the last duplicate (`src/estimator/config.py:171-181`).
  - The pipeline and scorer pass/look up this lossy map by key alone (`src/estimator/pipeline.py:218-228`; `src/pricing/score.py:161-179`).
- Impact: an integration work item can be validated/scored with the output-channel definition. Today the duplicated base hours happen to match, but allowed reasons differ, so legitimate integration complexity reasons can already be dropped; future catalog edits can silently change hours, stack, and sensitivity results.
- Fix guidance: make `(block_kind, key)` the identity throughout config, scoring, normalization, stack matching, and sensitivity, or enforce globally unique keys and rename existing collisions. Add a real-catalog test proving each work item resolves to its own block's definition.

### C-003 — Undocumented hard-coded policy overrides config-driven estimation

- Severity: **CRITICAL**
- Criterion: **RC-3 Hidden hardcoding**, **RC-4 Architecture**, `project_profile.md` and `estimate_pipeline.md`.
- Evidence:
  - Channel preferences and caps are embedded in code (`src/estimator/normalize_items.py:108-180`).
  - Knowledge-size selection and UI/output/integration caps are embedded in code (`src/estimator/normalize_items.py:184-237, 240-303`).
  - Deployment/GPU task types and code-added priced item keys are embedded in orchestration code (`src/estimator/profile_rules.py:300-388`).
  - `manuals/architecture.md:80-94` describes config/rule-driven decomposition but does not disclose the post-LLM normalization layer that can discard priced work.
- Impact: changing tracked estimator/pricing config is not sufficient to change business behavior. Hidden caps can suppress valid channels, integrations, outputs, and hours, making estimates difficult to explain or calibrate and violating the documented architecture.
- Fix guidance: move business policy lists, ranks, caps, and item mappings into validated tracked config; keep normalization as a pure evaluator over an explicit policy object; document the step and add policy-focused tests.

### I-004 — `src/llm` mixes ports, DTOs, config parsing, transport, factory, and readiness policy

- Severity: **IMPORTANT**
- Criterion: **RC-7 Quality/config/docs**, clean-architecture dependency direction.
- Evidence:
  - One module defines the domain-facing protocol, response DTO, transport exception, prompt substitution, concrete OpenAI SDK adapter, factory, lazy proxy, and readiness probe (`src/llm/client.py:28-260`).
  - Registry DTOs and file parsers are mixed in another module (`src/llm/registry.py:13-89`).
  - Application/domain orchestration imports its port and DTOs from the concrete infrastructure module (`src/assistant/pipeline.py:25-26`; `src/estimator/steps.py:25-26`).
  - `ProviderConfig.default_model` and `models` are loaded but task models are neither resolved through nor validated against them (`src/llm/registry.py:16-23, 43-57, 69-77`).
- Impact: the user's confusion is justified: dataclasses and the Protocol are not inherently wrong, but their roles are obscured by colocating multiple abstraction levels. Provider config has misleading fields, and changing transport/config policy risks touching application-facing types.
- Fix guidance: separate `ports`/application types, validated config schemas/loaders, OpenAI transport adapter, and composition/factory. Put the port in an inward-facing module and make the adapter depend on it. Either implement provider model aliases/defaults or remove those fields.

### I-005 — Configuration, transport, auth, and response failures collapse into one error

- Severity: **IMPORTANT**
- Criterion: **RC-6 Error handling and logging**.
- Evidence:
  - `LazyTaskClient` catches config/file/key failures and remaps all of them to `LlmUnavailable` (`src/llm/client.py:240-249`).
  - Startup readiness only logs a warning and continues (`src/api/main.py:56-63`).
  - Provider authentication/bad-request errors and exhausted transient failures share `LlmUnavailable` (`src/llm/client.py:130-153`).
  - Invalid model output after repair also becomes provider unavailable (`src/assistant/pipeline.py:270-278`; `src/estimator/steps.py:60-88`).
- Impact: operator misconfiguration, permanent authentication failure, transient outage, and model/schema failure all become the same client-facing 503 and nearly identical operational signal. Root cause and ownership are unclear.
- Fix guidance: define distinct configuration, transport, provider-rejection, and response-validation exceptions. Validate selected production tasks during composition, fail startup for static misconfiguration, and map only retryable runtime failures to 503.

### I-006 — Documented secret-file permissions are not enforced

- Severity: **IMPORTANT**
- Criterion: **RC-1 Security**, lead form contract §Config and env.
- Evidence:
  - The backend accepts any readable root `.env` (`src/core/settings.py:23-31`).
  - The RU loader reads its selected file without checking ownership or permission bits (`deploy/sweb/lead_handler/envfile.py:47-66`).
  - `deploy/sweb/.env.example:1-4` and the contract require the deployed file to be outside webroot and mode 0600.
- Impact: a mistakenly group/world-readable SMTP password or provider key is accepted silently. The Apache deny rules protect web access but not local users/processes on shared hosting.
- Fix guidance: for file-based secret loading, reject unsafe regular-file/symlink/permission states with a key-name-only diagnostic; allow an explicit development exception if needed. Add mode and symlink tests.

### I-007 — Production IP source is inconsistent with the only runnable backend topology

- Severity: **IMPORTANT**
- Criterion: **RC-1 Security (rate limit)**, **RC-8 Documentation drift**.
- Evidence:
  - The supplied run command binds Uvicorn to `127.0.0.1` (`scripts/dev/run.sh:6`), which implies a reverse proxy for remote production traffic.
  - The tracked production profile still uses `ip.source: direct` with no trusted proxies (`config/app.yaml:72-76`).
  - `resolve_client_ip` returns the immediate peer unless `trusted_proxy` is configured (`src/api/client_ip.py:33-51`).
  - `manuals/architecture.md:13-22, 84-86` says the backend ships to an EU host, while no tracked Docker/Caddy deployment artifacts described by the workspace architecture are present.
- Impact: behind a local reverse proxy every visitor can share one daily bucket, so one client can exhaust chat for everyone. Without tracked production topology, the no-IP-access-log and single-worker requirements cannot be verified end-to-end.
- Fix guidance: add the approved deployment artifacts, disable proxy access logging of client addresses, configure an exact trusted proxy/network, and test the deployed header chain. Update the implemented-architecture manual to distinguish implemented from planned deployment.

### I-008 — Failed chat turns do not emit complete operation metadata

- Severity: **IMPORTANT**
- Criterion: **RC-6 Error handling and logging**.
- Evidence:
  - `Assistant.handle` logs `chat_turn` only after all processing and session append succeed (`src/assistant/pipeline.py:161-190`).
  - Failure paths emit only `chat_error code=...`, with no action/step/duration or safe session-state outcome (`src/api/chat.py:90-99`).
  - Privacy tests assert absence of sensitive data but do not assert a structured failed-turn event (`tests/web/test_no_pd_in_logs.py:100-140`).
- Impact: outages and internal faults cannot be traced across classify/answer/orchestration boundaries, and a user message may remain in session after a failed turn without a corresponding turn record.
- Fix guidance: emit one metadata-only completion/failure event at the orchestration boundary with operation, failed step, safe error code, duration, model/prompt metadata already known, and no text/session/IP.

### I-009 — Public API documentation is inconsistent with the Russian-docstring rule

- Severity: **IMPORTANT**
- Criterion: **RC-7 Quality/config/docs**.
- Evidence: public LLM APIs use English docstrings or none, including `ChatModel`, `fill_prompt`, `LlmClient`, `create_task_client`, `LazyTaskClient`, `check_task_ready`, `load_providers`, `load_task`, `prompt_path`, and `read_prompt` (`src/llm/client.py:44-65, 66-106, 192-260`; `src/llm/registry.py:43-89`). Several public API route/helpers also lack explanatory docstrings (`src/api/chat.py:64-121`).
- Impact: the most confusing subsystem lacks consistent role/boundary documentation, reinforcing ambiguity around port versus adapter versus factory.
- Fix guidance: after the boundary split, add concise Russian docstrings to public APIs explaining layer, inputs, outputs, and exception semantics; avoid documenting obsolete mixed roles.

### N-010 — JSON parsing/repair orchestration is duplicated

- Severity: **NICE-TO-HAVE**
- Criterion: **RC-8 Readability/duplication**.
- Evidence: assistant parsing/repair lives in `src/assistant/pipeline.py:53-68, 212-232`; estimator implements a second version in `src/estimator/steps.py:31-88`.
- Impact: fence tolerance, repair prompts, token accounting, and error behavior can drift.
- Fix guidance: extract a small application-level structured-call helper parameterized by schema and accounting callback; do not put domain fallback policy into the transport.

### N-011 — Parallel estimator metadata and stack ordering are nondeterministic

- Severity: **NICE-TO-HAVE**
- Criterion: **RC-8 Readability/weak tests**.
- Evidence: item futures append work and metadata in completion order (`src/estimator/pipeline.py:178-191`), and downstream stack choices preserve that item order (`src/estimator/stack_rules.py:31-62`). The delay test checks only success/block count (`tests/integration/test_estimate_pipeline.py:190-200`).
- Impact: identical inputs can produce differently ordered JSON/meta, creating noisy diffs and complicating reproducibility.
- Fix guidance: retain original block indexes, collect results by index, and assert byte-stable normalized output across varied completion timing.

### N-012 — Browser runtime values are manually duplicated from SSOT/config

- Severity: **NICE-TO-HAVE**
- Criterion: **RC-8 Readability/duplication**.
- Evidence: widget contacts, policy/lead paths, copy, history cap, and max length are hard-coded (`ai_landing/js/widget.js:12-59`); `maxMessageChars` is manually synchronized with backend config (`ai_landing/js/config.js:1-8`).
- Impact: copy, privacy wording, contacts, and client/server caps can drift despite `content/` being documented as SSOT.
- Fix guidance: generate a small tracked public runtime/content artifact during the existing landing build/deploy step and have checks compare it with backend/content sources.

## Positive observations

- Raw chat input is redacted twice before sessions/LLM, and log tests aggressively check PD/IP absence (`src/api/chat.py:76-90`; `tests/web/test_no_pd_in_logs.py:63-140`).
- The lead-data boundary is clean: the EU API has no lead route, and the browser marker contains no form values.
- The RU handler validates origin, body size, controls/header injection, consent, and rate limits before delivery; spool and metadata files are designed for private modes.
- Model replies are grounded by retrieved IDs and link allow-lists, while the browser uses DOM text nodes rather than HTML injection.
- Configuration models generally forbid unknown tracked keys in the backend/estimator, and live secrets are absent from tracked provider config.

## Remediation-ticket backlog (split for @BugFixer)

Tickets are split into one file per commit scope. Give each file to a separate fixer run.

| File | Module | Tickets | Suggested commit |
|---|---|---|---|
| [`fix_cr001_estimator.md`](fix_cr001_estimator.md) | estimator / pricing | EST-001, PRICE-001, EST-002, EST-003 | one commit (or one per Critical) |
| [`fix_cr001_llm.md`](fix_cr001_llm.md) | llm / core settings | LLM-001…004, CORE-001 | one commit |
| [`fix_cr001_api.md`](fix_cr001_api.md) | API / deployment (+ WEB-001) | API-001, API-002, WEB-001 | one commit |

## Recommended implementation order

1. `fix_cr001_estimator.md` first — EST-001 is a privacy-boundary violation; then PRICE-001 → EST-002 → EST-003.
2. `fix_cr001_llm.md` — LLM-001 → LLM-002 → CORE-001 → LLM-003/LLM-004.
3. `fix_cr001_api.md` — API-002 (after or with LLM-002 codes) → API-001 (needs owner topology) → WEB-001 optional.
