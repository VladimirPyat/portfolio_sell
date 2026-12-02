# Tester instructions — Stage 3a (MVP thin launch)

**Role:** @Tester · start when progress shows `READY_FOR_TEST (part B)` (both coder parts done)  
**Plan:** `agent_docs/plans/stage_3a.md`  
**Coder briefs:** `instructions/coder_3a_a_backend.md`, `coder_3a_b_deploy_widget.md`  
**Contracts:** `http_api.md`, `assistant.md`  
**Rules:** `pd-boundary.mdc`, `backend-testing.mdc`, `tooling.mdc`, `command-execution.mdc`, `documentation.mdc`

**Run Mode:** offline in default sandbox. Live LLM scenario suite is **not** required to re-prove S1 for S3a exit (optional regression if time). **Prod smoke / DNS / TLS / Caddy cutover = owner HITL** — agents do not SSH; you prepare/fill `manuals/manual_testing.md` § S3a and verify offline gates. If Docker compose is needed locally for a smoke, escalate once or ask the owner; recommend Auto-review only for that batch, then switch back after `TEST_PASS` / report.

**Hard rules**
- Never open/print `.env`. Use `tmp_path` for traces.
- Do not weaken no-PD / no-IP log tests.
- Legal full audit and `.cursor/` rule copy are **out of exit** — smoke what works; draft/noindex OK.
- Bugs → `agent_docs/reports/bug_stage_3a_*.md` + `TEST_FAIL` in progress.

---

## 1. Offline tests you write / extend

| Area | Coverage |
|---|---|
| Chat API | `form_sent` route **absent** (404 or no route); `/chat` + `/health` still match `http_api.md`; miss still returns `miss_id` on `feedback_form` |
| CORS prod | Allowlist includes **both** `https://www.agents-lab.ru` and `https://agents-lab.ru` (OPTIONS / middleware); reject a random origin in prod profile |
| KB-miss log | Miss lines only; **no** `type: form_sent` writers remain (unit or web) |
| Mock estimate | Drive `scripts/mock_estimate/server.py` (subprocess or imported handler if testable): `mode:mock` → canned 200 shape; bad mode → 400; no body/IP in logs (caplog) |
| site_check | Green; spot-check fails if `lead_form.js` regains `/form_sent` (temporary edit → revert) |
| Gates | `scripts/dev/check.sh` green |

Prefer extending `tests/web/test_chat_api.py`, `tests/web/test_no_pd_in_logs.py`, `tests/unit/test_app_config.py`, new `tests/unit/test_mock_estimate.py` (or similar). No live-mail. No new packages.

Optional: one offline widget/DOM stub check that estimate fetch uses `mode: mock` and lead JS has no form_sent (Node stub like S1 if already patterned) — not blocking if site_check covers strings.

---

## 2. Acceptance (TEST_PASS offline)

| # | Check | Command |
|---|---|---|
| 1 | Offline gates | `source scripts/dev/env.sh && scripts/dev/check.sh` |
| 2 | site_check | `uv run --locked python -m dev.site_check` |
| 3 | New/extended tests §1 | all green |
| 4 | Git | `fix/cr001-llm-api` merged; `refactor/estimator-rewrite` **not** merged (verify with `git log` / `git branch --merged`) |
| 5 | Docs present | `manuals/deploy.md` contains DNS A → `193.228.139.99` and path-split / TLS steps; `manual_testing.md` has § S3a |

Write report `agent_docs/reports/test_stage_3a.md`. Append progress `TEST_PASS` (offline) or `TEST_FAIL`.

---

## 3. Owner prod smoke / HITL (you draft steps; owner executes)

Fill/confirm checklist in `manuals/manual_testing.md` § **S3a** (Russian), expected results only:

1. DNS: A `api.agents-lab.ru` → `193.228.139.99` resolves (owner creates record if not done).
2. HTTPS: `https://api.agents-lab.ru/health` → `{"status":"ok"}`, valid cert.
3. Chat: from site opened as `https://www.agents-lab.ru` **and** (if used) `https://agents-lab.ru` — widget gets a reply (CORS OK).
4. Estimate: «Оценить ТЗ» or curl `POST https://api.agents-lab.ru/estimate` with `{"mode":"mock"}` → canned Russian message.
5. Lead miss path: chat miss → `/lead.html` prefill → submit ok → **no** browser request to `/chat/miss/.../form_sent` (DevTools Network); email still arrives on RU.
6. Mock disable (optional): stop mock → chat still works; estimate fails gracefully.
7. T-S1-02: spot-check lead validation UX (likely done).
8. Caddy coexistence: old demos not on :80 (example moved to 8088) — owner notes what was done.

Mark HITL rows checked by owner. Full legal / RKN / policy finalization → later (not S3a blocker).

---

## 4. After TEST_PASS

- Append `agent_docs/progress/stage_3a.md`: `TEST_PASS` (+ HITL pending/complete as accurate).
- Remind owner: copy rule drafts from `agent_docs/drafts/cursor_rules/` when convenient (non-blocking); switch Run Mode back if Auto-review was used.
- Next stage frame: **S3** soft-launch wrap (prune cron, legal checklist consciously deferred or done).
