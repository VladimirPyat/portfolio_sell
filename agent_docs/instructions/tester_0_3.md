# Tester instructions — Stage 0.3

**Role:** @Tester
**Plan:** `agent_docs/plans/stage_0_3.md`
**Coder brief:** `agent_docs/instructions/coder_0_3.md`
**Contracts:** `lead_form.md` (§ Fixed in S0.3 is binding), `http_api.md`, `content.md`
**Rules:** `pd-boundary.mdc`, `backend-testing.mdc`, `backend-linting.mdc`, `tooling.mdc`, `command-execution.mdc`

**Run Mode:** allowlist + sandbox. No network. Never open, print or create any `.env` file; for handler runs use `LEAD_ENV_FILE` pointing at a fake file such as `.cache/lead_fake.conf`. The real-mail test is executed by the **owner** only.

Start on `READY_FOR_TEST` in `agent_docs/progress/stage_0_3.md`.

---

## 1. Tests you write

**`tests/unit/lead_handler/`** — SMTP mocked (fake sender object or `unittest.mock` on `smtplib.SMTP_SSL`), `tmp_path` state dir, injectable clock, fake env via `LEAD_ENV_FILE` / monkeypatched env. Cover:

| Area | Cases |
|---|---|
| Fields | phone only; phone + each of email / telegram / max; all three; missing phone → `invalid` (`fields` = names only); bad email; length caps; consent missing → `consent_required` |
| Phone | `8 (999) 123-45-67` → `+79991234567`; 10 digits → `+7…`; international 12 digits OK; < min / > max digits → `invalid` |
| Anti-spam | honeypot filled → `ok`, no send, not counted, log `spam`; `form_ts` too fast / too old → same; missing `form_ts` → accepted (no-JS path) |
| Origin | dev: localhost origins pass, other → `forbidden`; prod: only `site_origin`; prod with `require_https` and http → `forbidden`; prod with empty `site_origin` → `unavailable` |
| Limit | 3 accepted per IP-hash/day, 4th → `limit`; next day (clock) resets; old salt/counter files deleted; raw IP never in any state file |
| Delivery | success → `ok` + `lead_id` matching `^\d{6}-[0-9A-HJKMNP-TV-Z]{5}$`; subject `Заявка #<id> с сайта`; Reply-To = client email when given |
| Spool | SMTP error → spooled file 0600 in dir 0700, response `ok`; `flush` resends and deletes; older than 14 d → deleted + `expired`; 100 files → `unavailable` |
| Config/env | process env beats env file; `LEAD_LIMIT_PER_DAY=5` overrides config (type coerced); missing `LEAD_SMTP_PASSWORD` → `unavailable` + log `config_missing` with key name only |
| Responses | JSON when `Accept: application/json`; otherwise 303 to `/thanks.html`; error page links to `/lead.html`; non-POST → 405; body over `max_body_bytes` rejected |
| Logs | every outcome writes one metadata line; assert no field values (use phone/email/telegram samples from `tests/fixtures/pd_vectors.json` or fake lead fixtures) and no IP appear in the log or in any non-spool state file |

Fake lead payloads → `tests/fixtures/lead_samples.json` (fake data only).

**Backend config (D-028)** — `tests/unit/test_app_config.py`: dev profile loads with limits 20/1; `APP_ENV=prod` with empty `site_origin` → error at settings/app load; prod with a value → CORS allows only that origin (TestClient preflight); invalid `APP_ENV` rejected.

**`tests/live/test_lead_mail.py`** — marker `live_mail`; skipped unless the handler reports required keys present; sends one «Проверка доставки» via the real SMTP. You do **not** run it.

## 2. Acceptance (TEST_PASS)

| # | Check | Command / method |
|---|---|---|
| 1 | Offline gates | `source scripts/dev/env.sh && scripts/dev/check.sh` green (ruff/mypy/bandit include `deploy/sweb/`) |
| 2 | Markers | default pytest run deselects both `live` and `live_mail`; `scripts/dev/test_live.sh` does not select `live_mail` |
| 3 | Handler tests | table above all green |
| 4 | Stdlib boundary | `deploy/sweb/lead_handler` imports only stdlib (grep/AST check; no `src`, `dev`, third-party) |
| 5 | Site check | `uv run --locked python -m dev.site_check` green; spot-check it really fails when `consent` is pre-checked (temporary local edit, then revert) |
| 6 | Local end-to-end | `LEAD_ENV_FILE=.cache/lead_fake.conf` (fake user/password/to; `LEAD_SMTP_HOST=127.0.0.1`, `LEAD_SMTP_PORT=9` closed) → `uv run --locked python -m lead_handler serve` from `deploy/sweb/` → submit `lead.html` via `curl` (form-encoded, `Origin: http://127.0.0.1:5500`) → JSON `ok` + lead ID, spool file appears in the dev state dir; no-JS path returns 303. Clean the dev state dir afterwards (`mv` to `.trash/`). |
| 7 | Bundle | `scripts/deploy/build_sweb_bundle.sh --noindex --probe` → zip contains `public_html/{index.html,lead.html,thanks.html,lead.cgi,.htaccess,probe.cgi,robots.txt}` and `lead_app/{lead_handler/,lead_config.json,env.example.txt}`; **no** `.env`, no `state/`, no `__pycache__`; `robots.txt` disallows all; `lead.cgi` has LF endings and the chosen shebang |
| 8 | Landing | every page header has «Оставить заявку» → `lead.html`; widget has the same button; `cases/*` use `../lead.html` |
| 9 | Backend | `GET /health` still 200 in dev |

Report → `agent_docs/reports/test_stage_0_3.md` (verdict + evidence). Append `TEST_PASS` / `TEST_FAIL` to `agent_docs/progress/stage_0_3.md`.

## 3. HITL for the owner (`manuals/manual_testing.md` § S0.3)

Make sure the section contains these rows (owner ticks them; you do not):

**Probe** — record: HTTPS on `agents-lab.ru.swtest.ru` works; Python version/path from `probe.cgi`; TCP 465 / 587 OK?; cron in panel?; `probe.cgi` deleted afterwards. Decision: sweb free / RU VPS.

**Local real mail** — `uv run --locked pytest tests/live/test_lead_mail.py -m live_mail` → mail «Проверка доставки #…» arrives at `vpyatnitsky@yandex.ru`.

**Hosting**
- [ ] Site opens over HTTPS; header button «Оставить заявку» on every page
- [ ] Form without consent is not sent; consent is not pre-checked
- [ ] Valid lead (phone only) → thanks page, mail «Заявка #ID с сайта» within a minute
- [ ] Lead with phone + email + Telegram + MAX → all shown in the mail; Reply-To = that email
- [ ] 4th lead from the same IP in a day → limit message
- [ ] JS off → form still works (redirect to thanks)
- [ ] `/lead_app/…`, `/.htaccess`, `/lead.cgi` source, any `.env` path → 403/404; `lead_app/` is outside `public_html`
- [ ] `robots.txt` disallows all on the tech domain
- [ ] Cron `flush` configured (if available) or noted «retry on next request»
