# Ticket — Improve LLM observability in chat

Status: OPEN · Owner discussion draft · Date: 2026-12-05  
Scope: FAQ chat runtime (`src/llm`, `src/assistant`, `src/api`) and diagnostics docs/tests.

## Why

Current logs expose stable error codes (`llm_config`, `llm_rejected`, `llm_transport`) but are still hard to triage quickly during incidents (provider billing issues, missing env keys, wrong provider/task wiring, model-level reject).  
Recent incident: chat returned 500 while root cause was provider-side `Arrearage`; resolution required manual `curl` debugging outside the app.

## Context

- `fix/cr001-llm-api` is already merged to `master` (`14b2bdd`).
- Existing safeguards are correct (no secret leakage, no raw prompt/user text, no provider body in public API errors).
- Need better **operator-facing** signal without weakening PD/secrets boundaries.

## Goal

Make backend logs and local diagnostics sufficient to identify whether failure is:
1) local config/env problem,  
2) provider permanent reject (4xx family),  
3) provider transport/transient outage (429/5xx/network),  
without opening `.env` or adding unsafe logs.

## Proposed deliverables

1. **Structured LLM diagnostics enrichment**
   - Extend `llm_not_configured` / `llm_fail_fast` / `chat_turn failure` metadata with safe fields:
     - `task`, `provider`, `model`
     - `provider_http_status` (if present)
     - normalized `provider_error_class` (e.g. `arrearage`, `auth`, `quota`, `bad_request`, `unknown_4xx`)
     - `request_id` (internal correlation id)
   - Keep payload text, API keys, raw provider response body out of logs.

2. **Deterministic error mapping table (docs)**
   - Add a short runbook section: `llm_code` + status + likely cause + next check command.
   - Include practical checks for `OPENAI_API_KEY` / `QWEN_API_KEY` presence and direct provider smoke.

3. **Optional debug mode for local troubleshooting**
   - Introduce explicit debug flag (dev-only) for extra non-sensitive fields in logs.
   - Fail-safe: flag ignored/disabled in `prod` if policy requires.

4. **Chat diagnostics tests**
   - Add/extend tests for error classification branches:
     - missing key (`llm_config`)
     - provider 4xx permanent reject (`llm_rejected`)
     - transport retry exhaustion (`llm_transport`)
   - Assert no sensitive data in logs.

## Acceptance criteria

- On chat failure, operator can identify root-cause class from one backend log line + runbook.
- `scripts/dev/check.sh` passes.
- No regression of PD/secrets constraints:
  - no raw user text in logs,
  - no API keys,
  - no full provider error bodies.
- API client response contract unchanged (`internal`/`provider_unavailable` mapping remains stable unless explicitly approved).

## Non-goals

- No change to business behavior/routing of assistant.
- No provider fallback automation in this ticket.
- No policy/legal text rewrite.

## Open questions for owner

1. Should we add a tiny health/diagnostics endpoint for provider readiness in dev only, or keep diagnostics log-only?
2. Is exposing `provider_http_status` in API error payload (dev only) acceptable, or keep API payload fully opaque?
3. Priority: run this before or after finishing S3 prod HITL checklist?

