# Stage 0.3 — Hosting probe + trial lead form (RU hosting → Yandex Mail)

Status: PHASE_B (instructions ready) · Updated: 2026-10-31
Frame: masterplan v1.3 APPROVED (amended) — D-022…D-028. Contracts: `lead_form.md` (REFINED in S0.3), `http_api.md` (CORS by mode), `content.md`.
Instructions (Phase B, after ✅): `agent_docs/instructions/coder_0_3.md`, `tester_0_3.md`.

## 1. Goal

Put the current `ai_landing/` on sweb.ru **free** (tech domain) with a working lead form: browser → same-origin `POST /lead` → stdlib handler → email «Заявка #<lead_id>» from `vladimirpyatnitskij@yandex.ru` to `vpyatnitsky@yandex.ru`; spool + retry on SMTP failure. No CRM. Also split backend env/config per D-028 (`config/app.yaml`, `APP_ENV`, Bitrix settings removed).

The stage has two halves:
- **S0.3a — local (agents):** handler, form, config/env split, tests, bundle script, manuals. Fully verifiable on the dev machine.
- **S0.3b — hosting (owner + checklist):** probe, upload, HITL. Decides sweb free vs RU VPS.

## 2. Scope

### In
| Area | Deliverable |
|---|---|
| `deploy/sweb/lead_handler/` | stdlib package: config + env-file loader, validation, phone normalization, honeypot/time trap, Origin check, IP-hash daily limit, SMTP sender, spool/retry/expiry, metadata log, WSGI app; CLI `python -m lead_handler {serve,flush,selftest}` |
| `deploy/sweb/public_html/` | thin CGI entry `lead.cgi` + `.htaccess` (rewrite `/lead` → `lead.cgi`, deny dotfiles/json/py) |
| `deploy/sweb/lead_config.json` | `dev` / `prod` profiles, keys per `lead_form.md` |
| `deploy/sweb/probe/` | one-off `probe.cgi` (version, paths, outbound TCP to `smtp.yandex.ru:465/587`, HTTPS flag, rewrite check) — deleted from hosting after the probe |
| `scripts/deploy/build_sweb_bundle.sh` | builds `data/tmp/sweb_bundle/{public_html,lead_app}` + `data/tmp/sweb_bundle.zip` from the repo; never copies any `.env` / `state/`; `--noindex` writes `robots.txt` `Disallow: /`; `--probe` adds `probe.cgi` |
| Landing | separate page `lead.html` with the form; «Оставить заявку» button in the header of **every** page and in the widget → `lead.html`; `thanks.html`; `js/lead_form.js` (fills `form_ts`, fetch with JSON accept, error texts); form CSS in `components.css` (+ `pages/lead.css` if needed); Metrica masking classes on inputs (no counter) |
| Content | `content/site/lead_form.md` (labels, hints, consent text, thanks/error texts); policy/consent placeholders name the real flow (form → RU hosting → Yandex Mail; spool ≤ 14 d) |
| Backend (D-028) | `config/app.yaml` (`dev`/`prod`: `log_level`, `chat_limit_per_day`, `estimate_limit_per_day`, `site_origin`); `Settings` reads `APP_ENV` + profile; Bitrix fields and env-based CORS/limits/log removed; CORS dev open (no credentials), prod = `[site_origin]`, missing → fail at start |
| Gates | `pyproject.toml` tool config: pytest `pythonpath` + `deploy/sweb`, marker `live_mail`; mypy covers `lead_handler`; `scripts/dev/{test,check,lint,typecheck}.sh` include `deploy/sweb/` and exclude `live_mail`; `site_check` lead-form checks + secret scan of `deploy/sweb/` |
| Manuals | `deploy.md`, `configuration_guide.md`, `quickstart.md`, `manual_testing.md`, `architecture.md` tree |

### Out
CRM sink; messenger ping; SmartCaptcha; chat/estimate API; EU deploy; real domain DNS; Metrica counter install (only masking hooks unless the owner gives an ID — Q4); widget API base switch (Q3); legal texts final (placeholders + `noindex`).

## 3. Fixed design choices (Planner, within the frame)

| Point | Choice |
|---|---|
| Endpoint | `POST /lead` (`.htaccess` rewrite → `lead.cgi`). If the probe shows no `mod_rewrite`: form `action="/lead.cgi"` — one attribute change, no code change. |
| Lead ID | `YYMMDD-XXXXX` — UTC date + 5 Crockford-base32 chars from `secrets`; no PD, no IP. |
| Phone | Keep digits only. 11 digits starting with `8` → replace with `7`; 10 digits → prefix `7`; accept `phone_digits_min..max` (10..15). Stored/mailed as `+<digits>`. |
| Extra contacts | `email` ≤ 254, simple syntax check; `telegram`, `max` free text ≤ 64, trimmed. Any combination 0…3. |
| No-JS | `form_ts` is set by JS. Missing `form_ts` → time trap skipped (honeypot, Origin, limit still apply). Present but out of window → silent spam. |
| Env file | Handler reads `<app dir>/.env` itself (`deploy/sweb/.env` locally); process env overrides; `LEAD_<KEY>` overrides config keys. Values never logged. |
| Local run | `python -m lead_handler serve` (wsgiref, `127.0.0.1:5500`): serves `ai_landing/` + `POST /lead` on one origin, `APP_ENV=dev`, state in `deploy/sweb/state/`. |
| Retry | `python -m lead_handler flush` for cron; without cron — bounded flush at the start of each POST (`flush_batch`). |
| Live mail | `tests/live/test_lead_mail.py` marked `live_mail`, run only by the owner: `uv run --locked pytest tests/live/test_lead_mail.py -m live_mail`. Never in `test.sh`, `check.sh`, `test_live.sh`. On hosting the same check: `python3 -m lead_handler selftest --send` over SSH. |
| Tests | `tests/unit/lead_handler/` (SMTP mocked, tmp state dir, fake PD from `tests/fixtures/`). |
| Hosting layout | sweb site folder `/home/s/scaredmai2/agents-lab_ru/` (domains `agents-lab.ru`, `agents-lab.ru.swtest.ru`; Apache 2.2 + CGI on). `public_html/` ← `ai_landing/*` + `lead.cgi` + `.htaccess`; sibling `lead_app/` (outside webroot) ← `lead_handler/`, `lead_config.json`, `.env` (0600, owner), `state/` (0700). `lead.cgi` finds `../lead_app` relative to itself (no hardcoded home path). Handler app dir = parent of the `lead_handler` package (`deploy/sweb/` locally, `lead_app/` on hosting). |
| Upload | No git on hosting — owner uploads a **zip** from `build_sweb_bundle.sh` (`public_html/` + `lead_app/`) via the sweb file manager into the site folder and extracts it; sets `lead.cgi` 755. `.htaccess` uses Apache 2.2-compatible directives (`Order`/`Deny`, with a 2.4 `<IfModule mod_authz_core.c>` branch). |
| API base per mode | Not in S0.3 (S1). When added: tracked JS config chosen by mode, mirroring `APP_ENV`. |

## 4. Steps

**S0.3a (agents)**
1. Backend env/config split (D-028) + update tests for `Settings` / CORS.
2. `lead_handler` package + `lead_config.json` + `public_html/` entry + `.htaccess`.
3. Offline tests for every `lead_form.md` error code and spool path; `live_mail` test file.
4. Landing form, `thanks.html`, `lead_form.js`, CSS, widget link; `content/site/lead_form.md`; policy/consent placeholder update.
5. `site_check` + scripts/dev + `pyproject.toml` gate config.
6. `probe.cgi` + `build_sweb_bundle.sh`.
7. Manuals.

**S0.3b (owner, checklist in `manual_testing.md`)**
1. sweb free account + site exist (done: `agents-lab_ru`). Fill requisites for Let's Encrypt; enable HTTPS for the tech domain.
2. Build `--probe` bundle, upload `probe.cgi` to `public_html/`, open it over HTTPS, record results in `manual_testing.md`, delete it.
3. Branch: HTTPS + Python ≥ 3.11 CGI + outbound SMTP OK → continue. Any of them blocked → `agent_docs/reports/BLOCKED.md` («move to RU VPS») and stop; RU VPS gets its own short plan.
4. Build bundle (`--noindex`), upload zip, extract, `chmod 755 public_html/lead.cgi`, create `lead_app/.env` (0600) from the template; optional `selftest --send` if SSH is available.
5. Browser lead; HITL list; cron entry for `flush` if the panel offers cron.

## 5. Exit criteria

| Criterion | How |
|---|---|
| Offline gates | `scripts/dev/check.sh` green (incl. `deploy/sweb/`, `site_check` lead-form rules) |
| Handler behaviour | unit tests: all error codes, phone-only + each extra-contact combo, honeypot/time trap, Origin per profile, limit + daily rotation, spool → retry → delete, expiry 14 d, cap 100, prod fail-fast, no field values / IP in logs |
| Local live mail | owner runs the `live_mail` test once → mail arrives with `#lead_id` |
| Hosting | HTTPS site on the tech domain; browser lead arrives within a minute; honeypot lead not delivered; `.env`, config, `state/` not reachable over HTTP (403/404); `noindex` on |
| Backend | `APP_ENV=dev` runs as before; `APP_ENV=prod` without `site_origin` fails at start |

If the probe fails, the stage closes with S0.3a done + BLOCKED report; hosting moves to a RU VPS plan.

## 6. Libraries

None new. Handler = stdlib only. `pyproject.toml` changes are tool config only (pytest/mypy paths, marker).

## 7. Risks

Free tier: SMTP blocked, Let's Encrypt needs requisites, CGI path/permissions (`chmod 755` on `lead.cgi`), no support, files may vanish (repo is the source). Yandex app password delay 2–3 h; login blocks from hosting IPs. Spool = PD at rest (0600, 14 d). Parallel S1 work on the same landing/settings files (Q1).

## 8. User answers (2026-10-31, Phase A ✅)

1. S0.3 runs first; S1 continues after. S1 is mostly the assistant, overlap is small.
2. «Оставить заявку» = separate button in the header (every page) + in the widget → dedicated form page.
3. Widget API base → S1, via mode config (dev/prod).
4. Metrica counter → final deploy; only masking hooks now.
5. New paths approved.
6. Hosting: no git, file manager only → zip upload; `deploy.md` must give step-by-step instructions. Site folder `/home/s/scaredmai2/agents-lab_ru/public_html` (default kept).

## 9. Verification (preview)

`scripts/dev/check.sh`; `python -m lead_handler serve` + manual form submit locally; owner `live_mail` run; hosting HITL in `manuals/manual_testing.md` § S0.3.
