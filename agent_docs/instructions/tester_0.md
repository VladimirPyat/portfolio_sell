# Tester instructions — Stage 0

**Role:** @Tester  
**Plan:** `agent_docs/plans/stage_0.md`  
**Coder brief:** `agent_docs/instructions/coder_0.md`  
**Contracts:** `guard.md`, `llm_layer.md`, `http_api.md`, `content.md`

**Run Mode:** Use **Auto-review** (or escalate network) for `uv sync` if needed and for **live** Qwen smoke; offline gates stay in sandbox. Switch Run Mode back after `TEST_PASS`.

Do **not** implement product features. Do **not** invent Case A metrics, marketplace brands, Bitrix checks for S0 exit, or second LLM providers.

---

## Acceptance (must all pass for TEST_PASS)

| # | Check | Command / method |
|---|---|---|
| 1 | Offline gates | `source scripts/dev/env.sh && scripts/dev/check.sh` (lint + mypy + bandit + pytest `-m "not live"`) |
| 2 | PD unit vectors | pytest covers `tests/fixtures/pd_vectors.json` for `guard` |
| 3 | Widget PD parity | Same types/placeholders as vectors; at least fixture mirror or site_check/helper that JS patterns exist; manual spot-check in HITL |
| 4 | Health API | TestClient or curl against `GET /health` when app imported |
| 5 | Site check | `uv run --locked python -m dev.site_check` green |
| 6 | Live smoke | `scripts/dev/test_live.sh` or `uv run --locked pytest tests/live -q -m live` with `QWEN_API_KEY` — **≥1** Qwen (flash) success |
| 7 | Content/landing frame | Spot-check: two cases only (`order-scout`, `site-assistant`); no hackathon-reviews commercial case; Case A has **no** marketplace brand names; Case B has direct demo link `http://193.228.139.99/`; business-first tone |
| 8 | CSS / classes | Spot-check: styles in `ai_landing/css/{base,layout,components,pages/*}.css`; no systematic inline `style=` on layout; visual elements use classes |
| 9 | HITL checklist | Update + run relevant rows in `manuals/manual_testing.md` for S0 **without** requiring Bitrix test lead |

Report under `agent_docs/reports/` (e.g. `test_stage_0.md`) — verdict PASS/FAIL + evidence.

---

## Offline procedure

1. `source scripts/dev/env.sh`
2. If env missing: ask Coder; do not `uv add` new packages yourself.
3. `scripts/dev/check.sh` — must be green.
4. Confirm pytest deselects `live` by default.
5. Inspect `pd_vectors.json` coverage for PHONE, EMAIL, TELEGRAM/@, NUMERIC_ID (and that short years/prices are not over-redacted per vectors).
6. Run `python -m dev.site_check`; fail if secrets/webhook/CDN framework hits or if checker flags CSS policy failures defined by Coder.
7. Static review of `content/cases/*.md` and key HTML against stage_0 locked framing (no invented numbers on Case A).

---

## Live smoke (Qwen only)

1. Ensure `.env` has `QWEN_API_KEY` (do **not** print it).
2. Confirm task YAML points smoke at **flash** (or documented default).
3. Run live suite once with required permissions (`full_network` then `all` if needed per tooling).
4. Pass = non-empty model reply + usage metadata logged without message content.
5. Do **not** require OpenAI/Gemini/etc. for S0.

---

## HITL (`manuals/manual_testing.md`)

Rewrite S0 section to match deferred Bitrix. Minimum human checks:

- [ ] Home + both case pages open; Russian copy readable
- [ ] Case B «Открыть демо» → `http://193.228.139.99/`
- [ ] Contacts: email + Telegram correct
- [ ] Chat widget shell: PD warning visible; paste phone/email → UI shows redaction / placeholders
- [ ] No Bitrix webhook URL in page source / JS
- [ ] Policy/consent pages open (placeholder text OK; note draft)
- [ ] Optional: Metrica present/masked if counter wired

**Remove / defer** from S0 acceptance: «тестовая заявка в Битрикс24» (later stage).

---

## What Tester must NOT invent

- Extra dependencies or lockfile churn.
- Case A throughput/% figures.
- Marketplace / board brand names in reports or fixtures.
- Requirement for ≥2 LLM providers.
- Bitrix CRM form success as S0 gate.
- Full widget↔API chat E2E (S1).

---

## Failure handling

- Offline red → `agent_docs/reports/bug_*` or hand back to @BugFixer / @Coder with repro.
- Live-only red → note key/network; do not weaken offline gates to compensate.
- Site CSS policy gaps → FAIL with file:line examples; Coder must fix (designer-ready CSS is in scope).
