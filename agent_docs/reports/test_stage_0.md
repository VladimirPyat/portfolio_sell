# Test report — Stage 0

**Role:** @Tester  
**Instruction:** `agent_docs/instructions/tester_0.md`  
**Progress at start:** `READY_FOR_TEST`  
**Verdict:** **PASS**  
**Date:** 2026-10-30

---

## Acceptance table

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Offline gates (`scripts/dev/check.sh`) | PASS | Exit 0. ruff OK; mypy 14 files OK; bandit no medium/high; pytest **16 passed, 1 deselected** (live); site_check OK; `ALL OFFLINE GATES GREEN` |
| 2 | PD unit vectors | PASS | `tests/fixtures/pd_vectors.json`: EMAIL, PHONE (+7/8), TELEGRAM @ + t.me, NUMERIC_ID ≥10 digits, `keep_year_and_price` (150000 / 2024 not redacted), mixed, clean. Parametrized in `tests/unit/test_guard_redact.py` (`test_pd_vector[*]` + placeholders frozen) |
| 3 | Widget PD parity | PASS | `ai_landing/js/pd_redact.js` same placeholders; site_check asserts all four + `widget.js` calls `PdRedact`; HTML `.widget__warning` present; HITL still needed for paste spot-check |
| 4 | Health API | PASS | `tests/unit/test_health.py` + manual TestClient: `GET /health` → `200 {"status":"ok"}`. App routes: `/health` only (plus OpenAPI docs); no Bitrix/chat |
| 5 | Site check | PASS | Included in check.sh; standalone message `site_check OK`. No secrets/webhook/CDN/framework; no inline `style=` |
| 6 | Live smoke Qwen flash | PASS | `scripts/dev/test_live.sh -v` with permissions `all` (after `full_network` skipped: key not in process env / `.env` unreadable in sandbox). **1 passed** — `test_qwen_smoke_chat`, model `qwen-flash`. Task YAML: `config/llm/smoke_chat.yaml` → `qwen-flash`. Key not printed |
| 7 | Content/landing frame | PASS | Exactly two cases: `order-scout`, `site-assistant`. No hackathon-reviews case. Case A: no marketplace brand names; no invented %. Case B: `demo_url` / «Открыть демо» → `http://193.228.139.99/`. Business-first tone in content + HTML |
| 8 | CSS / classes | PASS | Styles in `ai_landing/css/{base,layout,components,pages/{home,case,faq}.css}`; HTML links those files; `rg style=` → no matches; class-based markup (`.widget*`, `.btn`, etc.) |
| 9 | HITL checklist | UPDATED | `manuals/manual_testing.md` S0 rewritten: human-only rows; Bitrix test lead deferred; auto gates referenced as Tester-owned. **Human unchecked items remain** (see below) |

---

## Commands (re-run by Tester)

```text
source scripts/dev/env.sh && scripts/dev/check.sh
# EXIT:0 — 16 passed, 1 deselected; site_check OK

# live: full_network → 1 skipped (QWEN_API_KEY unset in sandbox)
# live: all → 1 passed in 2.76s (EXIT:0)
scripts/dev/test_live.sh -v
```

Default pytest deselects live: collect-only showed **16/17** with 1 deselected.

---

## HITL remaining (human)

Unchecked in `manuals/manual_testing.md` § S0:

1. Open home + both case pages; Russian copy readable  
2. Case B «Открыть демо» → `http://193.228.139.99/`  
3. Contacts email + Telegram correct in browser  
4. Widget: PD warning visible; paste phone/email → UI placeholders  
5. No Bitrix webhook in View Source / JS (site_check already green; spot-check)  
6. Policy/consent open as draft  
7. Optional: Metrica counter / masking if wired (comment notes id `113766208` — confirm with owner)

**Not required for S0:** Bitrix CRM test lead; full widget↔API chat E2E.

---

## Defects

None blocking. No `bug_*` filed.

---

## Next step

Stage 0 **TEST_PASS**. Human completes HITL rows above for sign-off; then stage sign-off / proceed to S1 planning as product owner decides. No @Coder rework required from this run.
