# Test report — Stage 0.3 (S0.3a, local part)

**Role:** @Tester · **Date:** 2026-10-31 · **Spec:** `instructions/tester_0_3.md` · **Contract:** `contracts/lead_form.md` (§ Fixed in S0.3)

## Verdict: TEST_PASS

No product defects found. All acceptance checks in tester_0_3 §2 are green. The coder's deviations are consistent with the contract (see § Deviations). The hosting part (S0.3b) and the real-mail test are left to the owner (HITL).

## 1. Tests written

| File | Tests | Covers (tester_0_3 §1) |
|---|---|---|
| `tests/fixtures/lead_samples.json` | — | fake leads (phone only, each extra contact, all three), phone cases, bad emails |
| `tests/unit/lead_handler/helpers.py` | — | fake env, injectable clock, `FakeSender`, WSGI environ builder, state helpers |
| `tests/unit/lead_handler/test_validate.py` | 36 | phone normalization (8→7, 10 digits → +7, international 12 digits, < min / > max), field combinations, missing phone → `fields=["phone"]`, bad email, length caps (name 80, message 1000 with CRLF counted once, telegram/max 64, email 254, phone input 64), control characters, lead ID format `^\d{6}-[0-9A-HJKMNP-TV-Z]{5}$` + UTC date |
| `tests/unit/lead_handler/test_app_requests.py` | 55 | every field combination over WSGI, `invalid` without echoing values, `consent_required`, honeypot / too fast / too old / future / garbage `form_ts` → silent `ok` (no send, not spooled, not counted, log `spam`), missing `form_ts` → accepted (no-JS), dev origins and Referer fallback, foreign / missing / `null` Origin → 403, prod: only `site_origin`, HTTPS required (both Origin scheme and request), empty `site_origin` → 503, JSON vs 303 `/thanks.html`, HTML error page links to `/lead.html`, non-POST → 405 + `Allow: POST`, body > `max_body_bytes` → 413, wrong content type → 400, WSGI callable |
| `tests/unit/lead_handler/test_limit_delivery_spool.py` | 22 | 3 per IP-hash/day then 429, other IP unaffected, `LEAD_LIMIT_PER_DAY=5` (int), next day resets, old salt/counter files deleted, salt differs per day, raw IPv4/IPv6 never in any state file, modes 0700/0600; delivery: subject `Заявка #<id> с сайта`, From/To from env, Reply-To only when email given, body fields + received time, no PD in subject; spool on SMTP error (auth / refused / timeout) → `ok`, file 0600 in dir 0700; next POST flushes and deletes; flush stops at first failure; batch of 5; `flush_spool(batch=None)`; expiry after 14 days (`expired` with lead ID) and from `LEAD_SPOOL_RETENTION_DAYS`; 100 files → 503 `spool_full`, 99 → accepted; unwritable state dir → 503 |
| `tests/unit/lead_handler/test_config_env.py` | 18 | tracked config has all contract keys in both profiles + defaults; profile by `APP_ENV`; invalid `APP_ENV` → `ConfigError` / 503; override coercion (int, bool, list); bad override → error without echoing the value; env file parsing; process env beats env file (`LEAD_ENV_FILE`); `create_app()` reads fake env file + process env; missing / blank `LEAD_SMTP_PASSWORD` / `_USER` / `LEAD_MAIL_TO` → 503 + one log line `event=unavailable, reason=config_missing, keys=[name]`, no values |
| `tests/unit/lead_handler/test_meta_log.py` | 16 | exactly one metadata line per outcome (sent, spooled, spam ×2, invalid, consent_required, forbidden, unavailable ×2, method_not_allowed, body too large, limit); retry/expired sequence; scan of all non-spool state files for PD (phone / email / Telegram / MAX from `pd_vectors.json`, normalized phone), IP, password, SMTP user, mail-to; positive control (spool does hold the lead); invalid log lists field names only; meta log 0600 |
| `tests/unit/lead_handler/test_cli_mailer.py` | 14 | `SmtpSender`: `SMTP_SSL` on 465, STARTTLS on 587 (starttls → login → send), timeout from config; test message has no PD; CLI `selftest` prints key names only (`present`/`missing`, never values); `serve` refuses `APP_ENV=prod` before binding; `flush` without keys → 1; `flush` to closed port 127.0.0.1:9 keeps the spool, logs `retry_failed`, prints no PD; `flush` with mocked SMTP sends all; auth error → 1; dev static server: no traversal (`..`, `%2e%2e`, `..%2f`), dotfiles 404, POST → 405; router sends `/lead` and `/lead.cgi` to the handler |
| `tests/unit/lead_handler/test_stdlib_boundary.py` | 18 | AST import check: every `lead_handler/*.py`, `lead.cgi`, `probe.cgi` imports only `sys.stdlib_module_names` + `lead_handler`; CGI files LF + python3 shebang |
| `tests/unit/test_app_config.py` | 10 | dev profile 20/1, CORS `["*"]` without credentials; tracked prod (empty `site_origin`) → `AppConfigError` at `Settings()`; prod with blank origin → error before `create_app`; prod with value → preflight from `site_origin` 200 + ACAO, foreign origin 400 without ACAO; invalid `APP_ENV` (`staging`, `PROD`, …) → `ValidationError`; unknown profile key rejected. Uses `_env_file=None` (the real `.env` is never read) |
| `tests/live/test_lead_mail.py` | 1 | marker `live_mail`; reads env **inside** the test (deselected runs never touch the owner's env file); skips if required keys missing; sends «Проверка доставки #…» via the real SMTP. **Not run** (owner only). |

New: **189** offline tests + 1 live_mail test.

## 2. Acceptance (tester_0_3 §2)

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Offline gates | PASS | `scripts/dev/check.sh` exit 0: ruff OK (src, dev, tests, deploy/sweb); mypy «no issues in 29 source files»; bandit «No issues identified» (`-ll`); pytest **205 passed, 2 deselected**; site_check OK |
| 2 | Markers | PASS | default `pytest tests/ --collect-only` → 205/207 (2 deselected: `live`, `live_mail`); `pytest tests/live -m live` (= `test_live.sh`) → only `test_qwen_smoke_chat`; `pytest tests/live/test_lead_mail.py -m live_mail --collect-only` → 1 test (collection only, not executed) |
| 3 | Handler tests | PASS | table § 1 — all green |
| 4 | Stdlib boundary | PASS | `test_stdlib_boundary.py` (AST) green; `rg "^(from\|import) (src\|dev\|core\|api\|llm\|guard\|fastapi\|pydantic\|yaml\|httpx\|openai\|requests)" deploy/sweb/` → no matches |
| 5 | Site check | PASS | green; temporary `checked` on consent → `ERROR: ai_landing/lead.html: consent must not be pre-checked`, exit 1; reverted (byte-identical, `cmp`), green again |
| 6 | Local end-to-end | PASS | fake `.cache/lead_fake.conf` (SMTP 127.0.0.1:9) via `LEAD_ENV_FILE`; `serve` from `deploy/sweb/`: `GET /lead.html` 200; form POST with `Origin: http://127.0.0.1:5500` + JSON → `{"ok": true, "lead_id": "261031-3XTYJ"}`; no-JS → `303 Location: /thanks.html`; foreign Origin 403; 4th lead from same IP 429; `GET /lead` 405; traversal / `.htaccess` 404. State: 3 spool files `-rw-------` in `drwx------`; meta.log has `spooled` (ConnectionRefusedError) / `retry_failed` / `forbidden` / `limit` / `method_not_allowed`; no PD, IP, password in non-spool files. State moved to `.trash/sweb_state.tester_s03_e2e`. |
| 7 | Bundle | PASS | `build_sweb_bundle.sh --noindex --probe` exit 0; zip has `public_html/{index,lead,thanks}.html, lead.cgi, .htaccess, probe.cgi, robots.txt` and `lead_app/{lead_handler/, lead_config.json, env.example.txt, .htaccess}`; no `.env*`, `state/`, `__pycache__`, `*.pyc`; `robots.txt` = `User-agent: * / Disallow: /`; `lead.cgi` / `probe.cgi` / `.htaccess` 0 CR bytes, shebang `#!/usr/bin/python3.11`, mode 755; `env.example.txt` has empty `LEAD_SMTP_PASSWORD=`. Extra: bundled `lead.cgi` run as CGI → GET 405, POST 200 spooled, prod over HTTP 403 (state moved to `.trash/`). |
| 8 | Landing | PASS | header CTA «Оставить заявку» on all 10 pages (`lead.html`; `cases/*` → `../lead.html`); widget has `<a href="lead.html">Оставить заявку</a>` and updated warning; sitemap lists `lead.html`, not `thanks.html` |
| 9 | Backend | PASS | `test_health_ok` + `test_dev_cors_any_origin_without_credentials` (`GET /health` 200 in dev) |

## 3. Coder deviations — assessment

| Deviation | Verdict | Note |
|---|---|---|
| Port 587 → STARTTLS (465 stays `SMTP_SSL`) | Accept | Still TLS with cert verification (`ssl.create_default_context`); default config is 465. Tested by mock. Planner: add one line to `lead_form.md` § Delivery. |
| Flush stops at first SMTP failure; new lead goes straight to the spool | Accept | Matches «accept = delivered or spooled»; avoids a second timeout per request. Tested (one send attempt, two spool files, `retry_failed` + `spooled`). |
| 413 for oversized body, logged as `invalid` (`reason=body_too_large`) | Accept | Error code is `invalid` as in the contract; 413 is more precise than 400. Planner: mention in the error table. |
| Extra `retry_failed` event (also `method_not_allowed`, `consent_required`, `flush_error`, `spool_unreadable`) | Accept | Metadata only, no values (scanned). Planner: extend the outcome list in § Logging. |
| Bundle: `lead_app/.htaccess` deny-all, `/probe` rewrite with `--probe`, `X-Robots-Tag` with `--noindex` | Accept | Defence in depth / probe needs. Production bundle must be rebuilt **without** `--probe` (deploy.md says to delete `probe.cgi`). |
| Probe: TLS handshake on 465, REMOTE_ADDR class only | Accept | No env dump, no IP printed, only `../lead_app` existence check outside its dir. |
| Backend prod error = `AppConfigError` (RuntimeError), not ValueError | Accept | Raised at `Settings()` so `create_app` never runs. Invalid `APP_ENV` is still a pydantic `ValidationError` (echoes the mode name only — not a secret). |
| `api.main.create_app(settings)`; handler `create_app(app_dir, env, clock, sender_factory)` | Accept | Made the tests possible without monkeypatching globals. |

## 4. Observations (non-blocking, for @Planner / @CodeReviewer)

1. The bounded spool flush runs at the start of **every** POST, before the Origin and spam checks (as ordered in coder_0_3 §2). When the spool is non-empty and SMTP hangs, any foreign or bot POST costs up to `smtp_timeout_s` (10 s) of CGI time. It is bounded (stops at first failure) and spec-conform; consider moving the flush after the Origin check later.
2. `ai_landing/` is listed as «ignored» in `paths-access.mdc`, but `.gitignore` has no `ai_landing` line (`git status` shows `?? ai_landing/`). Probably from before S0.3; check before the first commit.
3. `public_html/.htaccess` denies `*.json` for the whole webroot — fine now (the landing has no JSON), but would block future static JSON assets.
4. Sandbox note: each sandboxed Shell call has its own network namespace and `kill` is denied, so the local E2E ran `serve` + `curl` in one command, and stopping the server needed a single `kill` outside the sandbox. No server is left running.

## 5. HITL for the owner

`manuals/manual_testing.md` § «S0.3 — хостинг и заявки» already contains every row from tester_0_3 §3 (probe table + decision, local real mail, hosting checklist incl. robots / cron / 403 paths); nothing added. The owner:

- runs `uv run --locked pytest tests/live/test_lead_mail.py -m live_mail` with the filled `deploy/sweb/.env` → mail «Проверка доставки #…» at `vpyatnitsky@yandex.ru`;
- does S0.3b on sweb per `manuals/deploy.md` (probe → decision → upload bundle without `--probe` → `lead_app/.env` 0600 → cron) and ticks the hosting rows.

## Commands

```
source scripts/dev/env.sh && scripts/dev/check.sh                        # exit 0
uv run --locked pytest tests/ -q --collect-only                          # 205/207
uv run --locked pytest tests/live -q -m live --collect-only              # qwen only
uv run --locked pytest tests/live/test_lead_mail.py -m live_mail --collect-only
uv run --locked python -m dev.site_check                                 # + negative spot-check
cd deploy/sweb && LEAD_ENV_FILE=…/.cache/lead_fake.conf uv run --locked python -m lead_handler serve
scripts/deploy/build_sweb_bundle.sh --noindex --probe                    # exit 0
```
