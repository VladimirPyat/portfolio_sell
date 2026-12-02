# Test report — Stage 3a (MVP thin launch)

Tester: @Tester · 2026-11-30 · Spec: `instructions/tester_3a.md`, contracts `http_api.md`, `assistant.md` · Start: `READY_FOR_TEST (part B)`.

## Verdict: **TEST_PASS** (offline)

Offline gates green. Prod DNS / TLS / VPS / Caddy cutover = **HITL pending owner** (not executed by agents; checklist in `manuals/manual_testing.md` § S3a). Live LLM suite not required for S3a exit.

## Acceptance (tester_3a §2)

| # | Check | Result |
|---|---|---|
| 1 | `scripts/dev/check.sh` | **PASS** exit 0 — ruff ✓, mypy ✓ (96 files), bandit no medium/high, **496 passed**, 21 deselected, site_check OK |
| 2 | `uv run --locked python -m dev.site_check` | **PASS** (`site_check OK`) |
| 3 | New/extended tests §1 | **PASS** (see below) |
| 4 | Git: `fix/cr001-llm-api` merged; `refactor/estimator-rewrite` **not** merged | **PASS** — `fix/cr001-llm-api` ancestor of HEAD (`14b2bdd`); `refactor/estimator-rewrite` on `--no-merged` |
| 5 | Docs: `deploy.md` DNS A → `193.228.139.99` + path-split/TLS; `manual_testing.md` § S3a | **PASS** — present; HITL checklist filled with expected results (owner unchecked) |

## Commands and exit codes

| # | Command | Sandbox | Exit | Result |
|---|---|---|---|---|
| 1 | `uv run --locked pytest tests/unit/test_mock_estimate.py tests/web/test_chat_api.py::test_cors_preflight_prod_www_and_apex tests/web/test_chat_api.py::test_chat_app_has_no_estimate_route -q` | default | 0 | 8 passed |
| 2 | `source scripts/dev/env.sh && scripts/dev/check.sh` | default | 0 | ALL OFFLINE GATES GREEN; 496 passed |
| 3 | site_check baseline | default | 0 | OK |
| 4 | site_check after temp `fetch("/chat/miss/x/form_sent")` in `lead_form.js` | default | 1 | 2 errors (`/form_sent`, `chat/miss`) — expected |
| 5 | site_check after restore | default | 0 | OK; `diff` bak == current |

## Offline tests written / extended (tester_3a §1)

| Area | Coverage | Where |
|---|---|---|
| Chat API | `form_sent` → 404; miss still returns `miss_id` on `feedback_form`; `/chat`+`/health` shapes; chat has **no** `/estimate` | `tests/web/test_chat_api.py` (existing + `test_chat_app_has_no_estimate_route`) |
| CORS prod | Allowlist www + apex; reject random origin | `test_cors_preflight_prod_www_and_apex` (new); tracked profile in `tests/unit/test_app_config.py` |
| KB-miss log | Miss lines only; no `type: form_sent` writers in `src/` | `tests/unit/assistant/test_miss_log.py`; `tests/web/test_no_pd_in_logs.py`; grep `src/` = comment only |
| Mock estimate | `mode:mock` → canned 200; bad/missing mode → 400; logs metadata-only (no body/IP); CORS reject; `/health` | **new** `tests/unit/test_mock_estimate.py` |
| site_check | Green; spot-check fails if `lead_form.js` regains `/form_sent` | confirmed (commands 3–5) |

No live-mail. No new packages. No `src/` edits by Tester.

## Owner HITL (pending — do not invent prod success)

Checklist: `manuals/manual_testing.md` § **S3a**. Deploy steps: `manuals/deploy.md` § «Бэкенд ассистента (EU)».

Owner must still:

1. Create/verify DNS A `api.agents-lab.ru` → `193.228.139.99`.
2. Deploy compose (chat:8080 + mock:8081) + host Caddy path split / TLS on the VPS (agents do not SSH).
3. Smoke: `/health`, chat from www (+ apex), `POST /estimate` `mode:mock`, lead miss without browser `form_sent`, optional mock-off, Caddy demos off `:80`.
4. Rebuild/upload sweb bundle with `--api-base https://api.agents-lab.ru`.
5. Mark checklist rows in `manual_testing.md` when done.

Non-blocking reminders: copy rule drafts from `agent_docs/drafts/cursor_rules/` when convenient; full legal / RKN / policy finalization deferred (not S3a blocker). Next frame: **S3** soft-launch wrap (prune cron, legal checklist).

## Defects

None blocking offline exit.

## Next step

Owner: prod HITL on VPS/DNS. After HITL complete → append progress `HITL_COMPLETE` (or file bugs). Stage soft sign-off offline is ready.
