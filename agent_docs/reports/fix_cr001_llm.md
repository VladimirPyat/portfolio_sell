# Fix tickets CR-001 — llm / core settings

Source: `agent_docs/reports/code_review_001.md`  
Owner: @BugFixer · Review-ID: **CR-001** · Verdict: FAIL  
Module scope: `src/llm/`, `src/core/settings.py` (secret-file loading only), RU `deploy/sweb/lead_handler/envfile.py` (CORE-001), imports in assistant/estimator/API composition that must follow the new LLM port  
Commit policy: **one commit for this file's tickets**. Do not change estimator pricing math, catalog keys, or production proxy topology (those are other ticket files).

## Why the user complained

`src/llm/client.py` currently mixes: domain Protocol, response DTO, transport exception, prompt substitution, OpenAI SDK adapter, factory, lazy proxy, and readiness probe. `registry.py` mixes DTOs and file parsers. Secrets flow is safe by value but hard to follow and late-validated.

## Secret / APP_ENV flow (do not break)

Backend:

`process environment (wins) / optional root .env → Settings aliases → APP_ENV → config/app.yaml profile → task YAML provider → providers.yaml api_key_env → Settings.api_key_for_env whitelist → LlmClient`

RU lead (CORE-001 only):

`process environment (wins) / LEAD_ENV_FILE or deploy app-dir .env → APP_ENV → lead_config.json → SmtpSender`

Never embed keys; never log values; never read real `.env` during review/debug.

## Findings to fix (this module)

### I-004 — `src/llm` mixes ports, DTOs, config parsing, transport, factory, and readiness policy

- Severity: **IMPORTANT** · Criterion: RC-7 Quality/config/docs
- Evidence: `src/llm/client.py:28-260`; `src/llm/registry.py:13-89`; application imports port/DTOs from the concrete infrastructure module; `ProviderConfig.default_model` / `models` loaded but unused for task model resolution.

### I-005 — Configuration, transport, auth, and response failures collapse into one error

- Severity: **IMPORTANT** · Criterion: RC-6 Error handling and logging
- Evidence: `LazyTaskClient` remaps config/file/key failures to `LlmUnavailable`; startup only warns; auth/bad-request and exhausted retries share one type; invalid structured output also becomes unavailable.

### I-006 — Documented secret-file permissions are not enforced

- Severity: **IMPORTANT** · Criterion: RC-1 Security
- Evidence: backend accepts any readable root `.env`; RU loader does not check ownership/mode; contract/example require 0600 outside webroot.

### I-009 — Public API documentation is inconsistent with the Russian-docstring rule

- Severity: **IMPORTANT** · Criterion: RC-7 Quality/config/docs
- Evidence: public LLM APIs use English docstrings or none.

### N-010 — JSON parsing/repair orchestration is duplicated

- Severity: **NICE-TO-HAVE**
- Evidence: assistant and estimator each implement parse/repair.

## Tickets

### Important

**LLM-001 — Split LLM port, schemas, config, adapter, and composition**

- Scope: `src/llm/` and imports in assistant/estimator/API composition.
- Acceptance criteria:
  - Application modules depend on an inward-facing chat-model port and response type.
  - OpenAI SDK details remain in an infrastructure adapter.
  - Provider/task config uses strict validated schemas.
  - Provider model aliases/defaults are either implemented and tested or removed.
- Dependencies: none.
- Suggested commit subject: `refactor(llm): split port, config, and OpenAI adapter`

**LLM-002 — Introduce explicit LLM error taxonomy and startup validation**

- Scope: LLM config/factory, API composition and mappings, tests.
- Acceptance criteria:
  - Static task/provider/prompt/key misconfiguration fails production startup.
  - Retryable transport, permanent provider rejection, and invalid structured output remain distinguishable in logs and code.
  - Public responses reveal no provider details or input.
- Dependencies: LLM-001.
- Suggested commit subject: `fix(llm): distinguish config, transport, and response errors`

**CORE-001 — Enforce safe secret-file loading**

- Scope: backend optional env-file selection, RU env loader, tests/manual guidance.
- Acceptance criteria:
  - Unsafe file type/symlink/mode is rejected outside an explicit dev allowance.
  - Diagnostics expose path/key category only, never values.
  - Process-environment-only deployment remains supported.
- Dependencies: none (can land in the same LLM commit or a tiny precede commit).
- Suggested commit subject: `fix(core): reject unsafe secret env files`

**LLM-003 — Document public LLM APIs in Russian**

- Scope: public APIs remaining after LLM-001.
- Acceptance criteria: every public port/config/adapter/factory API has a concise Russian docstring with role and raised exceptions.
- Dependencies: LLM-001.
- Include in the same commit after the split.

### Nice-to-have

**LLM-004 — Share structured-output call mechanics**

- Scope: assistant/estimator JSON parse-and-repair mechanics.
- Acceptance criteria: one tested helper owns parsing/repair mechanics while domain fallback policy remains in each caller.
- Dependencies: LLM-001, LLM-002.
- Suggested commit subject (if included): `refactor(llm): share structured JSON call helper`

## Implementation order (this commit set)

1. LLM-001
2. LLM-002 (+ update API exception mapping only as needed for the new taxonomy; leave failed-turn event work to `fix_cr001_api.md`)
3. CORE-001
4. LLM-003
5. LLM-004 (optional)

## Out of scope

- Estimator PD redaction / catalog identity / normalization policy (`fix_cr001_estimator.md`)
- Production proxy/IP topology and failed-turn completion events beyond the minimal exception-type mapping (`fix_cr001_api.md`)
- Widget copy generation

## Constraints

- Low-level HTTP/SDK I/O: prefer propagating clear typed exceptions upward; do not swallow.
- Logs: metadata only (task, model, prompt version, status class, token counts) — never prompts with user text, keys, or bodies.
- Do not read `.env`; use `.env.example` only.
- Russian docstrings on public APIs after the split.
- Run `scripts/dev/check.sh` before handing off; live LLM tests only if the owner asks.
