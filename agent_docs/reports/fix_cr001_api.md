# Fix tickets CR-001 — API / deployment (+ landing nice-to-have)

Source: `agent_docs/reports/code_review_001.md`  
Owner: @BugFixer · Review-ID: **CR-001** · Verdict: FAIL  
Module scope: `src/api/`, `src/assistant/` logging at the chat orchestration boundary, production `config/app.yaml` `ip` profile, tracked EU deploy artifacts if approved, `manuals/architecture.md` (deploy/IP drift), optional `ai_landing/` SSOT generation  
Commit policy: **one commit for this file's tickets**. Prefer not to redesign `src/llm/` here — consume exception codes from `fix_cr001_llm.md` (LLM-002) when available; if that file is not merged yet, keep a thin adapter mapping and note the dependency.

## Findings to fix (this module)

### I-007 — Production IP source is inconsistent with the only runnable backend topology

- Severity: **IMPORTANT** · Criterion: RC-1 Security (rate limit), RC-8 Documentation drift
- Evidence: `scripts/dev/run.sh` binds `127.0.0.1`; prod profile still `ip.source: direct` with no trusted proxies; architecture mentions EU host / Docker / Caddy while tracked deploy artifacts may be missing or incomplete.
- Impact: behind a local reverse proxy all clients can share one daily rate-limit bucket; no-IP-in-access-log cannot be verified end-to-end.

### I-008 — Failed chat turns do not emit complete operation metadata

- Severity: **IMPORTANT** · Criterion: RC-6 Error handling and logging
- Evidence: `Assistant.handle` logs `chat_turn` only on success; failure paths emit only `chat_error code=...` without step/duration; privacy tests do not assert a structured failed-turn event.
- Impact: outages are hard to triage across classify/answer boundaries.

### N-012 — Browser runtime values are manually duplicated from SSOT/config

- Severity: **NICE-TO-HAVE**
- Evidence: widget contacts/paths/copy/caps hard-coded; `maxMessageChars` manually synced with backend.

## Tickets

### Important

**API-001 — Define and verify production proxy/IP topology**

- Scope: approved EU deployment artifacts, production `ip` profile, deployment tests, architecture manual.
- Acceptance criteria:
  - One-worker / `--no-access-log` launch is tracked.
  - Only the actual proxy is trusted; spoofed forwarded headers are ignored.
  - Distinct clients receive distinct daily buckets through the deployed chain.
  - Proxy logs contain no raw client IP.
- Dependencies: deployment host/topology decision (owner). If topology is undecided → write `agent_docs/reports/BLOCKED.md` for API-001 only and still ship API-002 if possible.
- Suggested commit subject: `fix(api): align prod IP source with reverse-proxy topology`

**API-002 — Emit metadata-only failed-turn events**

- Scope: assistant/API orchestration logging and privacy tests.
- Acceptance criteria:
  - Every accepted chat request produces one success/failure completion event.
  - Event includes safe step/code/duration context and excludes text, session IDs in prod, IP/hash, headers, and secrets.
- Dependencies: LLM-002 for final error codes (from `fix_cr001_llm.md`). If LLM-002 is not merged, map existing exceptions and leave a TODO comment referencing LLM-002.
- Suggested commit subject: `fix(api): log metadata-only chat turn failures`

### Nice-to-have (landing)

**WEB-001 — Generate public widget runtime/copy from SSOT**

- Scope: existing static build/deploy tooling, widget config/copy, site checks.
- Acceptance criteria:
  - Contact/path/privacy copy and max length have one source.
  - Generated output contains no secrets.
  - Site checks fail on source/generated drift.
- Dependencies: none.
- Suggested commit subject: `chore(landing): generate widget runtime copy from SSOT`
- Include in this commit only if small; otherwise leave as a follow-up note in the fix report.

## Implementation order (this commit set)

1. API-002 (can proceed with current exception types; refine codes after LLM-002)
2. API-001 (after owner topology decision)
3. WEB-001 (optional)

## Out of scope

- Estimator clarification PD / catalog / normalization (`fix_cr001_estimator.md`)
- LLM module split and secret-file mode enforcement (`fix_cr001_llm.md`), except consuming new exception types for logging/HTTP mapping

## Constraints

- Never log raw message text, contacts, IP, IP hash, session IDs in prod completion events, headers, or secrets.
- Do not weaken `tests/web/test_no_pd_in_logs.py`; extend it for failed-turn metadata.
- Do not move lead handling to the EU backend.
- Do not read `.env` or print secrets.
- Run `scripts/dev/check.sh` before handing off.
