# Contract: lead form ↔ lead handler (RU hosting)

Status: REFINED in stage 0.3 (Planner, 2026-10-31)

Changelog:
- v1.3: new contract. Replaces the Bitrix24 CRM form (D-003 → D-023). Decisions D-022…D-027.
- v1.3 amended: phone required + any combination of email / Telegram / MAX (no single «preferred channel»); env vs config split with `dev`/`prod` profiles (D-028); retention 14 d and spool cap 100 come from config.
- S0.3 Planner: endpoint `POST /lead` (fallback `/lead.cgi`); lead ID `YYMMDD-XXXXX`; phone normalization; no-JS time-trap rule; config key names fixed; package `deploy/sweb/lead_handler/`, tests path, CLI. See § Fixed in S0.3.

## Purpose
The only channel for personal data (PD) in the system. The landing form posts to a handler on the **same origin** (RU shared hosting; RU VPS if the S0.3 probe fails). The handler delivers the lead to the owner's mailbox by SMTP. The EU backend is not involved.

## Boundaries
1. Browser form (`ai_landing/`, copy from `content/site/`) → handler: one POST endpoint on the landing origin (path fixed by @Planner in S0.3).
2. Handler → sink: email now (SMTP, Yandex); later a CRM sink (D-027) behind the same form contract.
3. Handler ↔ state dir (outside webroot): spool, IP-hash counters, metadata log.

## Input (form fields, `application/x-www-form-urlencoded`)
- `phone` — **required**; normalized to digits with country code; bounds from config.
- `email` — optional; basic syntax check.
- `telegram` — optional; `@username`, `t.me/…` link, or phone.
- `max` — optional; MAX nickname, link, or phone.
  Any combination of the three (0…3) is valid.
- `name` — optional, short (cap from config, default 80).
- `message` — optional (cap from config, default 1000); the form hints «без конфиденциальных данных».
- `consent` — required, checked by the user (never pre-checked); links to `policy` and `consent` pages.
- `website` — honeypot, must be empty.
- `form_ts` — render timestamp; elapsed fill time must be within `[min_fill_seconds, max_form_age_hours]`.
- Headers: `Origin` (or `Referer`) must match the active profile (dev: `allowed_origins` localhost list; prod: `site_origin`).
- No file uploads. Not passed through `guard` redaction — this channel is meant to carry PD.

## Output
- JSON clients (`Accept: application/json`): `{ok: true, lead_id}` on accept; `{ok: false, error, fields?}` on reject.
- No-JS clients: `303` redirect to the thanks page on accept; on reject — a simple error page with a link back.
- `lead_id`: short opaque id (no PD, no IP; format by Planner). The only identifier used in subjects, logs, and any future ping.
- Accept means «delivered **or** spooled for retry» — the user sees success once the lead is safely stored.

## Errors (machine codes → Russian texts in the form)
| Code | HTTP | When |
|---|---|---|
| `invalid` | 400 | missing/invalid field; `fields[]` lists names only — never echo values |
| `consent_required` | 400 | consent not checked |
| `forbidden` | 403 | Origin/Referer mismatch for the active profile |
| `limit` | 429 | > `limit_per_day` per IP-hash per day (default 3) |
| `unavailable` | 503 | secret/config missing (prod: empty `site_origin`), spool full, or state dir not writable → form shows owner email/Telegram |
Honeypot filled or out-of-window fill time → respond like success (`ok`) without delivery; log `spam` outcome.

## Delivery (email sink)
- SMTP SSL to config `smtp_host:smtp_port` (Yandex `smtp.yandex.ru:465`), login `LEAD_SMTP_USER` + app password `LEAD_SMTP_PASSWORD`.
- From `LEAD_SMTP_USER` (`vladimirpyatnitskij@yandex.ru`), To `LEAD_MAIL_TO` (the address shown on the site, `content/site/contacts.md`: `vpyatnitsky@yandex.ru`).
- Subject: «Заявка #<lead_id> с сайта» — no PD. Body: plain text UTF-8 with the fields, received-at time. Reply-To = client email when given.
- The email itself is the owner notification (D-024).

## Spool and retry (D-026)
- On SMTP failure: write the lead as one JSON file (0600) in `<state_dir>/spool/` (dir 0700, outside webroot); answer `ok`.
- Retry: cron flush if the tariff has cron; else a bounded flush (`flush_batch` files, short timeout) at the start of each POST.
- Delete the file right after a successful send. Expire (delete + `expired` meta line) after `spool_retention_days` (default **14**). More than `spool_max_files` (default **100**) → `unavailable`.

## Rate limit and IP
- Daily random salt file in the state dir; counter key = hash(salt + IP); salt and counters rotated daily, previous day deleted. Raw IP never written.

## Config and env (D-028)
- **Tracked config** `deploy/sweb/lead_config.json`, profiles `dev` / `prod`, selected by `APP_ENV`:
  `smtp_host`, `smtp_port`, `smtp_timeout_s`, `limit_per_day`, `min_fill_seconds`, `max_form_age_hours`, `spool_retention_days`, `spool_max_files`, `flush_batch`, `allowed_origins` (dev), `site_origin` (prod, required), `require_https` (prod true), `name_max`, `message_max`, `phone_digits_min`/`max`, `state_dir` (relative to app dir), `log_level`. Exact names fixed by Planner.
- **Env file** (`deploy/sweb/.env` locally; `<app dir>/.env`, 0600, on hosting; template `deploy/sweb/.env.example`): `APP_ENV`, `LEAD_SMTP_USER`, `LEAD_SMTP_PASSWORD` (secret), `LEAD_MAIL_TO`. Optional on hosting: `LEAD_<CONFIG_KEY_UPPER>` overrides any config key (owner permission). Process env wins over the file; the handler reads the file itself (no reliance on `SetEnv`).
- Missing required key → `unavailable` + meta log `config_missing` (key name only).
- dev: localhost origins, HTTP allowed, local `state_dir`; prod: `site_origin` + HTTPS required.

## Logging
One metadata line per request: timestamp, `lead_id` (if any), outcome (`sent` / `spooled` / `spam` / `limit` / `invalid` / `forbidden` / `unavailable` / `retry_sent` / `expired`), duration, SMTP error class. Never field values, never IP, never the password.

## Success check
- Offline (pytest, SMTP mocked): every error code; phone-only and each extra-contact combination; honeypot + time window; Origin per profile; limit + daily rotation; spool on failure → retry → delete; expiry by config; spool cap; config/env precedence and prod fail-fast; log lines contain no field values (reuse `tests/fixtures/pd_vectors.json` samples and assert absence in logs).
- Manual live-mail smoke: real send with the owner's `deploy/sweb/.env`, run by the human only (`live_mail` marker; never in `test_live.sh` / `check.sh`).
- HITL on hosting: browser lead arrives with `#lead_id`; `.env`, config, spool not reachable over HTTP.

## Fixed in S0.3 (Planner)
- **Endpoint:** `POST /lead` on the landing origin; `.htaccess` rewrites to `lead.cgi`. Without `mod_rewrite` the form uses `action="/lead.cgi"` (markup change only).
- **Lead ID:** `YYMMDD-XXXXX` — UTC date + 5 Crockford-base32 chars from `secrets`.
- **Phone:** digits only; 11 digits with leading `8` → `7`; 10 digits → prefix `7`; valid length `phone_digits_min..phone_digits_max` (10..15); mailed as `+<digits>`.
- **Extra contacts:** `email` ≤ 254 chars, simple syntax check; `telegram`, `max` ≤ 64 chars, trimmed, free text.
- **No-JS:** `form_ts` is filled by JS; missing → time trap skipped (honeypot, Origin, limit still apply); present and out of window → silent spam.
- **Config keys** (`deploy/sweb/lead_config.json`, both profiles): `smtp_host`, `smtp_port`, `smtp_timeout_s`, `limit_per_day`, `min_fill_seconds`, `max_form_age_hours`, `spool_retention_days`, `spool_max_files`, `flush_batch`, `allowed_origins`, `site_origin`, `require_https`, `name_max`, `message_max`, `contact_max`, `email_max`, `phone_digits_min`, `phone_digits_max`, `state_dir`, `log_level`.
- **Code layout:** package `deploy/sweb/lead_handler/` (stdlib); CGI entry `deploy/sweb/public_html/lead.cgi` + `.htaccess`; CLI `python -m lead_handler serve|flush|selftest [--send]`.
- **Tests:** `tests/unit/lead_handler/` (pytest `pythonpath` includes `deploy/sweb`); live mail `tests/live/test_lead_mail.py`, marker `live_mail`, owner-run only.

## Open points
Probe results (HTTPS on free, CGI Python path, outbound 465/587, cron, `mod_rewrite`) — recorded in `manuals/manual_testing.md` § S0.3 by the owner.
